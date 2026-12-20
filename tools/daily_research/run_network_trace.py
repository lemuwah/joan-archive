"""Bounded runner for the Greene/Smith money and trade query plan.

Search results are discovery leads only. This runner never verifies identities
or promotes a result to primary evidence.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import time
import uuid
from pathlib import Path
from typing import Any

import requests

from network_trace_plan import build_network_trace_plan


def select_diverse_queries(plan, limit, families=None):
    """Select queries round-robin, optionally restricted to named families."""
    if limit < 1:
        raise ValueError("Query limit must be at least 1")

    available = list(dict.fromkeys(item["family"] for item in plan))

    if families is not None:
        if not families:
            raise ValueError("Select at least one family when using family selection.")
        unknown = [family for family in families if family not in available]
        if unknown:
            raise ValueError(
                "Unknown family name(s): "
                + ", ".join(unknown)
                + ". Available families: "
                + ", ".join(available)
            )
        requested = list(dict.fromkeys(families))
        if limit < len(requested):
            raise ValueError(
                f"--max-queries ({limit}) must be at least the number "
                f"of selected families ({len(requested)})."
            )
        plan = [
            item for family in requested
            for item in plan if item["family"] == family
        ]

    families_by_name = {}
    family_order = []
    for item in plan:
        family = item["family"]
        if family not in families_by_name:
            families_by_name[family] = []
            family_order.append(family)
        families_by_name[family].append(item)

    selected = []
    round_index = 0
    target_count = min(limit, len(plan))
    while len(selected) < target_count:
        added_this_round = False
        for family in family_order:
            if round_index < len(families_by_name[family]):
                selected.append(families_by_name[family][round_index])
                added_this_round = True
                if len(selected) == target_count:
                    break
        if not added_this_round:
            break
        round_index += 1

    return selected

from sweep import ia_search, loc_search, source_result_status, aggregate_query_status


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "research_queue" / "network_trace_runs"

SEARCHERS = {
    "internet_archive": ia_search,
    "library_of_congress": loc_search,
}


def run(args: argparse.Namespace) -> tuple[Path, Path]:
    if args.max_queries < 1:
        raise ValueError("--max-queries must be at least 1")
    if args.rows < 1:
        raise ValueError("--rows must be at least 1")
    if args.delay < 0:
        raise ValueError("--delay cannot be negative")
    if not args.sources:
        raise ValueError("Select at least one catalog source.")

    plan = select_diverse_queries(
        build_network_trace_plan(),
        args.max_queries,
        getattr(args, "families", None),
    )
    output_dir = Path(args.output) if args.output else DEFAULT_OUTPUT
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}-{uuid.uuid4().hex}"
    result_path = output_dir / f"network-trace-{run_id}.jsonl"
    summary_path = output_dir / f"network-trace-{run_id}.summary.json"

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "joan-archive-network-trace/0.1 "
            "(historical research; discovery only)"
        )
    })

    records: list[dict[str, Any]] = []
    loc_paused_status: int | None = None
    try:
        # Exclusive creation prevents overwriting a previous run.
        with result_path.open("x", encoding="utf-8") as output:
            for planned in plan:
                record = {
                    **planned,
                    "run_id": run_id,
                    "run_timestamp_utc": timestamp,
                    "requested_sources": list(args.sources),
                    "rows_per_source": args.rows,
                    "source_results": {},
                    "results": [],
                    "status": "DRY_RUN" if args.dry_run else "PENDING_HUMAN_REVIEW",
                }

                if not args.dry_run:
                    for index, source_name in enumerate(args.sources):
                        source_record: dict[str, Any] = {"results": []}

                        if (
                            source_name == "library_of_congress"
                            and loc_paused_status is not None
                        ):
                            source_record["error"] = (
                                "Library of Congress request skipped for the "
                                f"remainder of this run after HTTP "
                                f"{loc_paused_status}."
                            )
                        else:
                            try:
                                source_record["results"] = SEARCHERS[source_name](
                                    session, planned["query"], args.rows
                                )
                            except Exception as error:
                                source_record["error"] = (
                                    f"{type(error).__name__}: {error}"
                                )
                                if (
                                    source_name == "library_of_congress"
                                    and isinstance(error, requests.HTTPError)
                                    and error.response is not None
                                    and error.response.status_code in (429, 503)
                                ):
                                    loc_paused_status = error.response.status_code

                        source_record["status"] = source_result_status(
                            source_record
                        )
                        record["source_results"][source_name] = source_record
                        record["results"].extend(source_record["results"])

                        if index < len(args.sources) - 1:
                            time.sleep(args.delay)

                    record["status"] = aggregate_query_status(
                        record["source_results"]
                    )

                output.write(json.dumps(record, ensure_ascii=True) + "\n")
                output.flush()
                records.append(record)
    finally:
        session.close()

    summary = {
        "run_id": run_id,
        "run_timestamp_utc": timestamp,
        "planner": "network_trace_plan",
        "plan_size": len(build_network_trace_plan()),
        "queries_selected": len(plan),
        "selected_families": list(dict.fromkeys(r["family"] for r in records)),
        "sources_requested": list(args.sources),
        "rows_per_source": args.rows,
        "dry_run": args.dry_run,
        "found_queries": sum(r["status"] == "FOUND" for r in records),
        "partial_queries": sum(r["status"] == "PARTIAL" for r in records),
        "no_result_queries": sum(r["status"] == "NO_RESULTS" for r in records),
        "error_queries": sum(r["status"] == "ERROR" for r in records),
        "human_review_required": True,
        "evidence_promotion_performed": False,
        "note": (
            "Catalog hits are discovery leads. Errors are not negative findings. "
            "No identity or historical claim is verified by this runner."
        ),
        "result_file": result_path.name,
    }

    # Also use exclusive creation for the summary.
    with summary_path.open("x", encoding="utf-8") as output:
        json.dump(summary, output, indent=2, ensure_ascii=True)
        output.write("\n")

    return result_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        help="Output directory (default: research_queue/network_trace_runs)",
    )
    parser.add_argument(
        "--max-queries",
        type=int,
        default=5,
        help="Maximum planned queries to execute (default: 5)",
    )
    parser.add_argument(
        "--families",
        nargs="+",
        metavar="FAMILY",
        help=(
            "Optional family names to select explicitly. "
            "Without this option, the normal round-robin selection is unchanged."
        ),
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=5,
        help="Maximum results per selected catalog and query (default: 5)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.5,
        help="Pause between catalog requests, in seconds (default: 0.5)",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=sorted(SEARCHERS),
        default=["internet_archive"],
        help="Catalogs to query; defaults to Internet Archive only",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Write a uniquely named plan artifact without catalog requests",
    )
    args = parser.parse_args()

    result_path, summary_path = run(args)
    print(f"Wrote results: {result_path}")
    print(f"Wrote summary: {summary_path}")
    print("Evidence promotion: none")


if __name__ == "__main__":
    main()
