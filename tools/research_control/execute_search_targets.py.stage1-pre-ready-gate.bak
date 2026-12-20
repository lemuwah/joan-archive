#!/usr/bin/env python3
"""Execute explicitly eligible research targets without promoting historical claims."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROL_TOOLS = ROOT / "research_control" / "tools"
if str(CONTROL_TOOLS) not in sys.path:
    sys.path.insert(0, str(CONTROL_TOOLS))

import requests
import yaml

from event_spine import EVENT_FILE, record_event
from record_search_arrivals import append_unique, build_arrival
from record_found_artifacts import (
    append_unique as append_found_artifact,
    build_found_artifacts,
)
from search_targets import mark_target_executed
from route_search_results import route_search_result

TARGET_FILE = ROOT / "research_queue" / "SEARCH_TARGETS.yml"
RESULT_DIR = ROOT / "research_queue" / "search_results"

IA_ENDPOINT = "https://archive.org/advancedsearch.php"
LOC_ENDPOINT = "https://www.loc.gov/search/"

MAX_RETRIES = 3
INITIAL_BACKOFF = 1.0
MAX_BACKOFF = 30.0


def request_with_retry(
    session: requests.Session,
    url: str,
    *,
    params: dict,
    timeout: int = 30,
) -> requests.Response:
    """Perform a bounded HTTP request with transient-error backoff.

    Search failures remain failures after the retry budget is exhausted.
    They are never converted into NO_RESULTS.
    """
    last_error = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = session.get(url, params=params, timeout=timeout)

            if response.status_code == 429 or 500 <= response.status_code < 600:
                if attempt == MAX_RETRIES:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = min(float(retry_after), MAX_BACKOFF)
                    except ValueError:
                        wait = min(
                            INITIAL_BACKOFF * (2 ** attempt),
                            MAX_BACKOFF,
                        )
                else:
                    wait = min(
                        INITIAL_BACKOFF * (2 ** attempt),
                        MAX_BACKOFF,
                    )

                wait += random.uniform(0, 0.25)
                time.sleep(wait)
                continue

            response.raise_for_status()
            return response

        except requests.RequestException as error:
            last_error = error

            if attempt == MAX_RETRIES:
                raise

            wait = min(
                INITIAL_BACKOFF * (2 ** attempt),
                MAX_BACKOFF,
            )
            wait += random.uniform(0, 0.25)
            time.sleep(wait)

    raise last_error or RuntimeError("SEARCH_REQUEST_FAILED")


def load_targets(path: Path) -> dict:
    if not path.exists():
        return {"targets": []}

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data.setdefault("targets", [])
    return data


def build_query(target: dict) -> str:
    parts = []

    people = target.get("person_slots") or []
    variants = target.get("name_variants") or []
    families = target.get("record_families") or []
    jurisdictions = target.get("jurisdictions") or []

    names = []
    for value in people + variants:
        value = str(value).strip()
        if value and value not in names:
            names.append(value)

    if names:
        parts.append("(" + " OR ".join(f'"{name}"' for name in names) + ")")

    if families:
        parts.append(
            "(" + " OR ".join(f'"{family}"' for family in families) + ")"
        )

    if jurisdictions:
        parts.append(
            "(" + " OR ".join(f'"{place}"' for place in jurisdictions) + ")"
        )

    return " ".join(parts) or target.get("question", "").strip()


def ia_search(session: requests.Session, query: str, rows: int) -> list[dict]:
    response = request_with_retry(
        session,
        IA_ENDPOINT,
        params={
            "q": query,
            "fl[]": ["identifier", "title", "creator", "date", "description"],
            "rows": rows,
            "page": 1,
            "output": "json",
        },
    )

    docs = response.json().get("response", {}).get("docs", [])

    return [
        {
            "source": "internet_archive",
            "record_id": doc.get("identifier"),
            "title": doc.get("title"),
            "creator": doc.get("creator"),
            "date": doc.get("date"),
            "url": (
                f"https://archive.org/details/{doc.get('identifier')}"
                if doc.get("identifier")
                else None
            ),
            "description": doc.get("description"),
        }
        for doc in docs
    ]


def loc_search(session: requests.Session, query: str, rows: int) -> list[dict]:
    response = request_with_retry(
        session,
        LOC_ENDPOINT,
        params={"q": query, "fo": "json", "c": rows},
    )

    return [
        {
            "source": "library_of_congress",
            "record_id": item.get("id"),
            "title": item.get("title"),
            "creator": item.get("contributor")
            or item.get("contributor_names"),
            "date": item.get("date"),
            "url": item.get("id"),
            "description": item.get("description"),
        }
        for item in response.json().get("results", [])
    ]


def execute_target(
    target: dict,
    rows: int,
    delay: float,
    dry_run: bool,
) -> dict:
    target_id = target["target_id"]
    query = build_query(target)
    executed_at = dt.datetime.now(dt.timezone.utc).isoformat()

    record = {
        "target_id": target_id,
        "question": target.get("question", ""),
        "target_status": target.get("status"),
        "execution_status": "DRY_RUN" if dry_run else "EXECUTED",
        "executed_at": executed_at,
        "query": query,
        "results": [],
        "errors": [],
        "source_results": {},
        "note": (
            "Search output is a source lead only. It does not establish "
            "historical proof, identity, or certainty."
        ),
    }

    if dry_run:
        return record

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "joan-archive-target-executor/1.0 "
            "(research use; contact repository owner)"
        )
    })

    for source_name, search in (
        ("internet_archive", ia_search),
        ("library_of_congress", loc_search),
    ):
        source_record = {
            "results": [],
            "error": None,
        }

        try:
            source_results = search(session, query, rows)
            source_record["results"] = source_results
            record["results"].extend(source_results)
        except Exception as error:
            source_record["error"] = str(error)
            record["errors"].append({
                "source": source_name,
                "error": str(error),
            })

        record["source_results"][source_name] = source_record
        time.sleep(delay)

    attempted_sources = len(record["source_results"])
    failed_sources = len(record["errors"])

    if failed_sources == attempted_sources and attempted_sources:
        record["result_status"] = "ERROR"
    elif failed_sources:
        record["result_status"] = "PARTIAL"
    elif record["results"]:
        record["result_status"] = "FOUND"
    else:
        record["result_status"] = "NO_RESULTS"

    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", help="Execute one target ID")
    parser.add_argument(
        "--targets-file",
        default=str(TARGET_FILE),
        help="Path to the target YAML file",
    )
    parser.add_argument("--rows", type=int, default=10)
    parser.add_argument("--delay", type=float, default=0.25)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build the execution record without network calls",
    )
    args = parser.parse_args()

    targets_file = Path(args.targets_file)
    data = load_targets(targets_file)
    targets = data["targets"]

    selected = [
        target for target in targets
        if target.get("status") in {"READY_SHADOW", "READY"}
        and (not args.target or target.get("target_id") == args.target)
    ]

    if args.target and not selected:
        matching = [
            target for target in targets
            if target.get("target_id") == args.target
        ]

        if not matching:
            raise SystemExit(f"TARGET_NOT_FOUND: {args.target}")

        raise SystemExit(
            f"TARGET_NOT_EXECUTABLE: {args.target} "
            f"status={matching[0].get('status')}"
        )

    if not selected:
        print("NO_READY_TARGETS")
        return

    system_tests = [
        target for target in selected
        if target.get("target_type") == "SYSTEM_TEST"
    ]

    if system_tests and not args.dry_run:
        ids = ", ".join(target["target_id"] for target in system_tests)
        raise SystemExit(
            f"SYSTEM_TEST_NETWORK_BLOCKED: {ids}"
        )

    if args.dry_run:
        for target in selected:
            result = execute_target(
                target=target,
                rows=args.rows,
                delay=args.delay,
                dry_run=True,
            )
            print(
                f"DRY_RUN {target['target_id']} "
                f"query={result['query']!r}"
            )
        return

    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    for target in selected:
        result = execute_target(
            target=target,
            rows=args.rows,
            delay=args.delay,
            dry_run=args.dry_run,
        )

        # Each execution gets its own artifact; never reuse a prior result file.
        run_id = uuid.uuid4().hex
        output_path = RESULT_DIR / f"{target['target_id']}.{run_id}.json"
        result["run_id"] = run_id

        # Publish the result first so a later event never points to a
        # result artifact that has not been created.
        with output_path.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

        event = record_event(
            agent="SEARCH_EXECUTOR",
            action="SEARCH_TARGET_EXECUTED",
            target=target["target_id"],
            laws=target.get("laws", []),
            search_scope={
                "query": result["query"],
                "sources": [
                    "internet_archive",
                    "library_of_congress",
                ],
                "rows": args.rows,
                "run_id": run_id,
            },
            evidence=str(output_path),
            result=result.get("result_status", result["execution_status"]),
            status=result["execution_status"],
            contradiction=target.get("disproof_record", ""),
            next_action=(
                "Send captured search results through the four-agent "
                "review chain; do not promote directly to proof."
            ),
            parent_event=target.get("origin_event", ""),
            event_class="RESEARCH",
            event_file=EVENT_FILE,
        )

        result["event_id"] = event["event_id"]

        # Atomically attach the event ID while preserving the published file
        # if writing the updated version fails.
        temporary_path = output_path.with_name(output_path.name + ".tmp")
        with temporary_path.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        temporary_path.replace(output_path)

        # Route only actual discoveries. The finalized artifact and its
        # execution event are the authority; the router verifies both.
        if result.get("result_status") in {"FOUND", "PARTIAL"}:
            artifact_sha256 = hashlib.sha256(
                output_path.read_bytes()
            ).hexdigest()
            source_reference = {
                "source_kind": "EXECUTOR_RESULT_ARTIFACT",
                "artifact_path": str(output_path),
                "artifact_sha256": artifact_sha256,
                "execution_event_id": event["event_id"],
            }

            try:
                routing_result = route_search_result(
                    result=result,
                    source_target=target,
                    target_file=targets_file,
                    event_file=EVENT_FILE,
                    source_reference=source_reference,
                )

                # The router can complete source routing while Quest
                # membership propagation fails. Preserve each such failure
                # independently; it does not invalidate the search result.
                for propagation_error in (
                    routing_result.get("quest_propagation_errors", [])
                    if isinstance(routing_result, dict)
                    else []
                ):
                    if not isinstance(propagation_error, dict):
                        propagation_error = {
                            "stage": "UNKNOWN",
                            "error": repr(propagation_error),
                        }

                    try:
                        record_event(
                            agent="SEARCH_ROUTER",
                            action="QUEST_MEMBERSHIP_PROPAGATION_FAILED",
                            target=propagation_error.get(
                                "target_id", target["target_id"]
                            ),
                            laws=target.get("laws", []),
                            search_scope={
                                "artifact_path": str(output_path),
                                "artifact_sha256": artifact_sha256,
                                "execution_event_id": event["event_id"],
                                "source_target_id": target["target_id"],
                                "quest_id": propagation_error.get("quest_id", ""),
                                "stage": propagation_error.get("stage", "UNKNOWN"),
                                "routing_receipt_event_id": propagation_error.get(
                                    "routing_receipt_event_id", ""
                                ),
                            },
                            evidence=str(output_path),
                            result="QUEST_PROPAGATION_FAILED",
                            status="REVIEW",
                            contradiction=str(
                                propagation_error.get(
                                    "error", "Unspecified Quest propagation error"
                                )
                            ),
                            next_action=(
                                "Review and retry Quest membership propagation. "
                                "The search result and source evidence remain "
                                "independently preserved."
                            ),
                            parent_event=event["event_id"],
                            event_class="RESEARCH",
                            event_file=EVENT_FILE,
                        )
                    except Exception as logging_error:
                        print(
                            "WARNING: could not record Quest propagation "
                            f"failure for {target['target_id']}: {logging_error}"
                        )

            except Exception as error:
                # Failure reporting is best-effort: its own failure must
                # never suppress independent source-arrival/artifact writes.
                try:
                    record_event(
                        agent="SEARCH_ROUTER",
                        action="SEARCH_RESULT_ROUTING_FAILED",
                        target=target["target_id"],
                        laws=target.get("laws", []),
                        search_scope={
                            "artifact_path": str(output_path),
                            "artifact_sha256": artifact_sha256,
                            "execution_event_id": event["event_id"],
                        },
                        evidence=str(output_path),
                        result="ROUTING_FAILED",
                        status="REVIEW",
                        contradiction=str(error),
                        next_action=(
                            "Review router failure. Executor source arrivals "
                            "and found artifacts must remain independently "
                            "preserved."
                        ),
                        parent_event=event["event_id"],
                        event_class="RESEARCH",
                        event_file=EVENT_FILE,
                    )
                except Exception as logging_error:
                    print(
                        "WARNING: search-result routing failed for "
                        f"{target['target_id']}: {error}; failure receipt "
                        f"could not be recorded: {logging_error}"
                    )
                else:
                    print(
                        "WARNING: search-result routing failed for "
                        f"{target['target_id']}: {error}"
                    )

        # Record one schema-compatible research arrival per source.
        # Source errors remain SEARCH_ERROR; they are never converted
        # into negative search results.
        for source_name, source_record in result["source_results"].items():
            arrival = build_arrival(
                target=target,
                execution=result,
                source_name=source_name,
                source_results=source_record["results"],
                source_error=source_record["error"],
                artifact_ref=str(output_path),
                execution_event_id=event["event_id"],
            )
            append_unique(arrival)

            found_artifacts = build_found_artifacts(
                arrival=arrival,
                source_results=source_record["results"],
            )
            for artifact in found_artifacts:
                append_found_artifact(artifact)

        if result.get("result_status") in {"FOUND", "NO_RESULTS"}:
            mark_target_executed(
                target["target_id"],
                target_file=targets_file,
            )

        print(f"EXECUTED {target['target_id']} -> {output_path}")


if __name__ == "__main__":
    main()
