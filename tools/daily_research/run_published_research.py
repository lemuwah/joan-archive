"""Bounded runner for published historical research discovery.

Catalog results are discovery leads, not verified historical evidence.
This runner never promotes publication hits into verified claims.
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

from published_research_plan import build_published_research_plan
from sweep import (
    aggregate_query_status,
    ia_search,
    loc_search,
    source_result_status,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "research_queue" / "published_research_runs"

SEARCHERS = {
    "internet_archive": ia_search,
    "library_of_congress": loc_search,
}


def select_diverse_queries(plan, limit, families=None):
    """Select publication queries round-robin, optionally by family."""
    if limit < 1:
        raise ValueError("--max-queries must be at least 1")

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

    by_family = {}
    family_order = []
    for item in plan:
        family = item["family"]
        if family not in by_family:
            by_family[family] = []
            family_order.append(family)
        by_family[family].append(item)

    selected = []
    round_index = 0
    target_count = min(limit, len(plan))

    while len(selected) < target_count:
        added = False
        for family in family_order:
            if round_index < len(by_family[family]):
                selected.append(by_family[family][round_index])
                added = True
                if len(selected) == target_count:
                    break
        if not added:
            break
        round_index += 1

    return selected


def run(args: argparse.Namespace) -> tuple[Path, Path]:
    if args.max_queries < 1:
        raise ValueError("--max-queries must be at least 1")
    if args.rows < 1:
        raise ValueError("--rows must be at least 1")
    if args.delay < 0:
        raise ValueError("--delay cannot be negative")
    if not args.sources:
        raise ValueError("Select at least one catalog source.")

    unknown_sources = [name for name in args.sources if name not in SEARCHERS]
    if unknown_sources:
        raise ValueError("Unknown catalog source(s): " + ", ".join(unknown_sources))

    full_plan = build_published_research_plan()
    plan = select_diverse_queries(
        full_plan,
        args.max_queries,
        getattr(args, "families", None),
    )

    output_dir = Path(args.output) if args.output else DEFAULT_OUTPUT
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}-{uuid.uuid4().hex}"
    result_path = output_dir / f"published-research-{run_id}.jsonl"
    summary_path = output_dir / f"published-research-{run_id}.summary.json"

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "joan-archive-published-research/0.1 "
            "(historical research; discovery only)"
        )
    })

    records: list[dict[str, Any]] = []
    loc_paused_status: int | None = None
    interruption: KeyboardInterrupt | None = None

    try:
        # Exclusive creation protects prior research runs.
        with result_path.open("x", encoding="utf-8") as output:
            for planned in plan:
                record = {
                    **planned,
                    "plan_status": planned["status"],
                    "run_id": run_id,
                    "run_timestamp_utc": timestamp,
                    "requested_sources": list(args.sources),
                    "rows_per_source": args.rows,
                    "source_results": {},
                    "results": [],
                    "status": "DRY_RUN" if args.dry_run else "PENDING_HUMAN_REVIEW",
                    "evidence_status": "NOT_VERIFIED",
                    "human_review_required": True,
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

                        source_record["status"] = source_result_status(source_record)
                        record["source_results"][source_name] = source_record
                        record["results"].extend(source_record["results"])

                        if index < len(args.sources) - 1:
                            time.sleep(args.delay)

                    record["status"] = aggregate_query_status(record["source_results"])

                # Search outcomes never alter verification status.
                record["evidence_status"] = "NOT_VERIFIED"
                record["human_review_required"] = True

                output.write(json.dumps(record, ensure_ascii=True) + "\n")
                output.flush()
                records.append(record)
    except KeyboardInterrupt as error:
        interruption = error
    finally:
        session.close()

    summary = {
        "run_id": run_id,
        "run_status": "INTERRUPTED" if interruption is not None else "COMPLETED",
        "records_written": len(records),
        "interruption_reason": (
            f"{type(interruption).__name__}: {interruption}"
            if interruption is not None
            else None
        ),
        "run_timestamp_utc": timestamp,
        "planner": "published_research_plan",
        "plan_size": len(full_plan),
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
            "Publication/catalog hits are discovery leads only. Errors are not "
            "negative findings. Identity cautions must be reviewed. No historical "
            "claim or identity is verified by this runner."
        ),
        "result_file": result_path.name,
    }

    # Exclusive creation also protects the summary artifact.
    with summary_path.open("x", encoding="utf-8") as output:
        json.dump(summary, output, indent=2, ensure_ascii=True)
        output.write("\n")

    if interruption is not None:
        raise interruption

    return result_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        help="Output directory (default: research_queue/published_research_runs)",
    )
    parser.add_argument(
        "--max-queries",
        type=int,
        default=6,
        help="Maximum planned queries to execute (default: 6)",
    )
    parser.add_argument(
        "--families",
        nargs="+",
        metavar="FAMILY",
        help="Optionally restrict searches to named plan families.",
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
