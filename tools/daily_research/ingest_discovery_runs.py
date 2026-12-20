"""Lossless, retry-safe ingestion of completed discovery-run JSONL records.

Discovery observations preserve query provenance and source outcomes.
Catalog hits may create READY_SHADOW follow-up targets, but never verify
identity, promote evidence, or execute searches.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CONTROL_DIR = ROOT / "tools" / "research_control"

if str(CONTROL_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROL_DIR))

from search_targets import add_target  # noqa: E402


def _stable_id(prefix: str, payload: Any) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return prefix + hashlib.sha256(encoded).hexdigest()


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []

    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSONL in {path} at line {line_number}; "
                    "refusing to append to a potentially damaged ledger."
                ) from exc
            if not isinstance(row, dict):
                raise ValueError(
                    f"Expected a JSON object in {path} at line {line_number}."
                )
            rows.append(row)
    return rows


def _append_row(path: Path, row: dict) -> None:
    """Append one JSONL row and flush it to durable storage."""
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(
        row, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )

    with path.open("a", encoding="utf-8") as stream:
        stream.write(encoded + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _source_identifier(result: dict) -> str | None:
    """Build a namespaced stable identifier, preferring catalog record IDs."""
    source = result.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    source = source.strip().lower()

    record_id = result.get("record_id")
    if isinstance(record_id, str) and record_id.strip():
        identifier = record_id.strip()
    elif isinstance(record_id, (int, float)) and not isinstance(record_id, bool):
        identifier = str(record_id)
    else:
        url = result.get("url")
        if not isinstance(url, str) or not url.strip():
            return None
        identifier = url.strip()

    return f"{source}:{identifier}"


def _observation_id(record: dict) -> str:
    # Preserve the exact plan ID and query; do not collapse distinct searches.
    return _stable_id(
        "OBS-",
        {
            "planner": record.get("planner"),
            "run_id": record.get("run_id"),
            "plan_id": record.get("plan_id"),
            "query": record.get("query"),
            "status": record.get("status"),
        },
    )


def _payload_digest(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _stored_payload_digest(row: dict) -> str | None:
    digest = row.get("payload_digest")
    if isinstance(digest, str) and digest:
        return digest

    legacy_input = row.get("input_record")
    if isinstance(legacy_input, dict):
        return _payload_digest(legacy_input)

    return None


def _resolve_observation_version(
    record: dict,
    observation_id: str,
    rows: list[dict],
) -> tuple[str, str, str | None]:
    """Return a stable version ID and the row type needed for this payload."""
    digest = _payload_digest(record)
    logical_rows = [
        row
        for row in rows
        if row.get("row_type") in {"observation", "observation_version"}
        and (row.get("observation_id") or row.get("row_id")) == observation_id
    ]

    for row in logical_rows:
        if _stored_payload_digest(row) != digest:
            continue

        version_id = row.get("observation_version_id")
        if not version_id:
            version_id = (
                row["row_id"]
                if row.get("row_type") == "observation_version"
                else observation_id
            )
        return version_id, digest, None

    if not logical_rows:
        return observation_id, digest, "observation"

    version_id = _stable_id(
        "OBSV-",
        {
            "observation_id": observation_id,
            "payload_digest": digest,
        },
    )
    return version_id, digest, "observation_version"


def _build_observation_row(
    record: dict,
    observation_id: str,
    version_id: str,
    payload_digest: str,
    row_type: str,
) -> dict:
    row = {
        "row_type": row_type,
        "row_id": observation_id if row_type == "observation" else version_id,
        "observation_id": observation_id,
        "observation_version_id": version_id,
        "payload_digest": payload_digest,
        "planner": record.get("planner"),
        "run_id": record.get("run_id"),
        "plan_id": record.get("plan_id"),
        "family": record.get("family"),
        "query": record.get("query"),
        "status": record.get("status"),
        "source_results": record.get("source_results", {}),
        "results": record.get("results", []),
        "human_review_required": True,
        "evidence_status": "NOT_VERIFIED",
        "evidence_promotion_performed": False,
        "input_record": record,
    }
    if row_type == "observation_version":
        row["version_of"] = observation_id
    return row


def _build_target_link(
    *,
    observation_id: str,
    observation_version_id: str,
    run_id: str | None,
    plan_id: str | None,
    query: str | None,
    result: dict,
    source_identifier: str,
    target_id: str,
) -> dict:
    result_digest = _payload_digest(result)
    return {
        "row_type": "target_link",
        "row_id": _stable_id(
            "LINK-",
            {
                "observation_version_id": observation_version_id,
                "source_identifier": source_identifier,
                "target_id": target_id,
                "result_digest": result_digest,
            },
        ),
        "observation_id": observation_id,
        "observation_version_id": observation_version_id,
        "run_id": run_id,
        "plan_id": plan_id,
        "result_digest": result_digest,
        "query": query,
        "source_identifier": source_identifier,
        "source": result.get("source"),
        "record_id": result.get("record_id"),
        "url": result.get("url"),
        "title": result.get("title"),
        "target_id": target_id,
        "target_status": "READY_SHADOW",
        "identity_verified": False,
        "evidence_promotion_performed": False,
    }


def _matches_legacy_target_link(existing: dict, link: dict) -> bool:
    if (
        existing.get("row_type") != "target_link"
        or existing.get("observation_version_id")
    ):
        return False

    fields = (
        "observation_id",
        "source_identifier",
        "target_id",
        "run_id",
        "plan_id",
        "query",
        "source",
        "record_id",
        "url",
        "title",
    )
    return all(existing.get(field) == link.get(field) for field in fields)


def _append_target_link(
    link: dict,
    *,
    ledger: Path,
    rows: list[dict],
    existing_ids: set[str],
) -> bool:
    if link["row_id"] in existing_ids:
        return False

    if link["observation_version_id"] == link["observation_id"] and any(
        _matches_legacy_target_link(existing, link)
        for existing in rows
    ):
        return False

    appended = _append_once(ledger, link, existing_ids)
    if appended:
        rows.append(link)
    return appended


def _append_once(path: Path, row: dict, existing_ids: set[str]) -> bool:
    row_id = row["row_id"]
    if row_id in existing_ids:
        return False
    _append_row(path, row)
    existing_ids.add(row_id)
    return True


def _target_question(source_identifier: str) -> str:
    return (
        f"Review catalog record {source_identifier} for relevance to the "
        "Joan Greene research network. Inspect the underlying source; do not "
        "infer identity, kinship, location, or historical relevance from the "
        "search match alone."
    )


def ingest_records(
    records: list[dict],
    *,
    ledger_file: str | Path,
    target_file: str | Path,
    event_file: str | Path,
) -> dict:
    """Ingest already-produced query records without running any searches.

    Each input query creates one idempotent observation row. Each identifiable
    catalog result may create a READY_SHADOW target and a provenance link.
    All file paths are explicit so callers can use isolated test fixtures.
    """
    ledger_path = Path(ledger_file)
    targets_path = Path(target_file)
    events_path = Path(event_file)

    ledger_rows = _read_rows(ledger_path)
    existing_row_ids = {
        row.get("row_id") for row in ledger_rows if row.get("row_id")
    }

    observations_added = 0
    observation_versions_added = 0
    links_added = 0
    targets_considered = 0
    targets_created = 0

    for record in records:
        if not isinstance(record, dict):
            raise TypeError("Every discovery-run record must be a dictionary.")

        observation_id = _observation_id(record)
        version_id, payload_digest, new_row_type = _resolve_observation_version(
            record,
            observation_id,
            ledger_rows,
        )
        if new_row_type is not None:
            observation_row = _build_observation_row(
                record,
                observation_id,
                version_id,
                payload_digest,
                new_row_type,
            )
            if _append_once(ledger_path, observation_row, existing_row_ids):
                ledger_rows.append(observation_row)
                if new_row_type == "observation":
                    observations_added += 1
                else:
                    observation_versions_added += 1

        # A dry run is a plan, not a discovery. Never create targets from it.
        if record.get("status") not in {"FOUND", "PARTIAL"}:
            continue

        results = record.get("results", [])
        if not isinstance(results, list):
            continue

        for result in results:
            if not isinstance(result, dict):
                continue

            source_identifier = _source_identifier(result)
            if not source_identifier:
                # The observation still preserves the result, even without
                # a stable identifier suitable for target deduplication.
                continue

            targets_considered += 1
            question = _target_question(source_identifier)

            # The target API deterministically derives target_id from the
            # question and source identifier. Its return value alone does not
            # prove whether the target was newly created, so inspect storage.
            before_ids = {
                target.get("target_id")
                for target in _read_targets(targets_path)
            }

            target = add_target(
                question=question,
                reason=(
                    "Catalog hit discovered by query observation "
                    f"{observation_id}; source relevance and any identity "
                    "connection remain unverified."
                ),
                target_type="DOCUMENT",
                person_slots=[],
                jurisdictions=[],
                record_families=[],
                date_range={},
                name_variants=[],
                laws=[],
                source_identifier=source_identifier,
                target_file=targets_path,
                event_file=events_path,
            )

            if target["target_id"] not in before_ids:
                targets_created += 1

            link_row = _build_target_link(
                observation_id=observation_id,
                observation_version_id=version_id,
                run_id=record.get("run_id"),
                plan_id=record.get("plan_id"),
                query=record.get("query"),
                result=result,
                source_identifier=source_identifier,
                target_id=target["target_id"],
            )

            if _append_target_link(
                link_row,
                ledger=ledger_path,
                rows=ledger_rows,
                existing_ids=existing_row_ids,
            ):
                links_added += 1

    return {
        "records_received": len(records),
        "observations_added": observations_added,
        "observation_versions_added": observation_versions_added,
        "target_links_added": links_added,
        "targets_considered": targets_considered,
        "targets_created": targets_created,
        "evidence_promotion_performed": False,
        "search_execution_performed": False,
    }


def _read_targets(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is required to inspect the target queue.") from exc

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {path}.")
    targets = data.get("targets", [])
    if not isinstance(targets, list):
        raise ValueError(f"Expected a targets list in {path}.")
    return targets


def plan_records(
    records: list[dict],
    *,
    ledger_file: str | Path,
    target_file: str | Path,
    event_file: str | Path,
) -> dict:
    """Report prospective ingestion changes without modifying any file."""
    # Keep the same interface as ingest_records, but never write events.
    del event_file

    for record in records:
        if not isinstance(record, dict):
            raise TypeError("Every discovery-run record must be a dictionary.")

    prior_rows = _read_rows(Path(ledger_file))
    simulated_rows = list(prior_rows)
    existing_row_ids = {
        row.get("row_id") for row in prior_rows if row.get("row_id")
    }
    simulated_link_ids = {
        row.get("row_id")
        for row in prior_rows
        if row.get("row_type") == "target_link" and row.get("row_id")
    }
    existing_observation_ids = {
        row.get("observation_id") or row.get("row_id")
        for row in prior_rows
        if row.get("row_type") in {"observation", "observation_version"}
    }
    existing_target_ids = {
        target.get("target_id")
        for target in _read_targets(Path(target_file))
        if target.get("target_id")
    }

    planned_observation_ids: set[str] = set()
    new_observation_ids: set[str] = set()
    new_observation_version_ids: set[str] = set()
    candidate_target_ids: set[str] = set()
    candidate_link_ids: set[str] = set()
    new_link_ids: set[str] = set()
    candidate_hits = 0
    source_errors = 0

    for record in records:
        observation_id = _observation_id(record)
        planned_observation_ids.add(observation_id)
        version_id, digest, new_row_type = _resolve_observation_version(
            record,
            observation_id,
            simulated_rows,
        )

        if new_row_type is not None:
            observation_row = _build_observation_row(
                record,
                observation_id,
                version_id,
                digest,
                new_row_type,
            )
            if observation_row["row_id"] not in existing_row_ids:
                if new_row_type == "observation":
                    new_observation_ids.add(observation_id)
                else:
                    new_observation_version_ids.add(version_id)
                existing_row_ids.add(observation_row["row_id"])
                simulated_rows.append(observation_row)

        source_results = record.get("source_results", {})
        if isinstance(source_results, dict):
            for source_result in source_results.values():
                if isinstance(source_result, dict) and (
                    source_result.get("status") == "ERROR"
                    or source_result.get("error")
                ):
                    source_errors += 1

        # Only completed discovery records can propose catalog targets.
        if record.get("status") not in {"FOUND", "PARTIAL"}:
            continue

        results = record.get("results", [])
        if not isinstance(results, list):
            continue

        for result in results:
            if not isinstance(result, dict):
                continue

            source_identifier = _source_identifier(result)
            if not source_identifier:
                # Keep the hit in its observation; do not invent a target ID.
                continue

            candidate_hits += 1
            question = _target_question(source_identifier)

            # Match search_targets.add_target's identity calculation exactly.
            identity_payload = {
                "question": question,
                "target_type": "DOCUMENT",
                "person_slots": [],
                "jurisdictions": [],
                "record_families": [],
                "date_range": {},
                "name_variants": [],
                "source_identifier": source_identifier,
            }
            raw_identity = json.dumps(
                identity_payload,
                sort_keys=True,
                ensure_ascii=False,
            )
            target_id = "ST-" + hashlib.sha256(
                raw_identity.encode("utf-8")
            ).hexdigest()[:12]
            candidate_target_ids.add(target_id)

            link = _build_target_link(
                observation_id=observation_id,
                observation_version_id=version_id,
                run_id=record.get("run_id"),
                plan_id=record.get("plan_id"),
                query=record.get("query"),
                result=result,
                source_identifier=source_identifier,
                target_id=target_id,
            )
            link_id = link["row_id"]
            candidate_link_ids.add(link_id)

            if link_id in simulated_link_ids:
                continue
            if (
                version_id == observation_id
                and any(
                    _matches_legacy_target_link(existing, link)
                    for existing in simulated_rows
                )
            ):
                simulated_link_ids.add(link_id)
                continue

            new_link_ids.add(link_id)
            simulated_link_ids.add(link_id)
            simulated_rows.append(link)

    existing_candidates = candidate_target_ids & existing_target_ids
    new_candidates = candidate_target_ids - existing_target_ids

    return {
        "records_received": len(records),
        "observations_to_add": len(new_observation_ids),
        "observation_versions_to_add": len(new_observation_version_ids),
        "observations_already_present": len(
            planned_observation_ids & existing_observation_ids
        ),
        "candidate_hits": candidate_hits,
        "distinct_candidate_targets": len(candidate_target_ids),
        "candidate_target_links": len(candidate_link_ids),
        "target_links_to_add": len(new_link_ids),
        "target_links_already_present": len(
            candidate_link_ids - new_link_ids
        ),
        "existing_targets": len(existing_candidates),
        "new_targets": len(new_candidates),
        "source_errors": source_errors,
        "evidence_promotion_performed": False,
        "search_execution_performed": False,
        "files_modified": False,
        "plan_only": True,
    }


def _load_discovery_jsonl(paths: list[str | Path]) -> list[dict]:
    """Read and validate every input before allowing any ingestion writes."""
    records: list[dict] = []

    for input_path in paths:
        path = Path(input_path)

        if not path.is_file():
            raise ValueError(f"Input file does not exist or is not a file: {path}")

        with path.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.strip():
                    continue

                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Invalid JSONL in {path} at line {line_number}; "
                        "no ingestion was started."
                    ) from exc

                if not isinstance(record, dict):
                    raise ValueError(
                        f"Expected a JSON object in {path} at line {line_number}; "
                        "no ingestion was started."
                    )

                records.append(record)

    return records


def main(argv: list[str] | None = None) -> int:
    """Inspect saved discovery runs; write only when explicitly asked."""
    import argparse

    parser = argparse.ArgumentParser(
        description=(
            "Plan or ingest saved discovery-run JSONL files. "
            "No searches are executed and evidence is never promoted."
        )
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        metavar="JSONL",
        help="One or more existing discovery-run JSONL files.",
    )
    parser.add_argument(
        "--ledger",
        required=True,
        help="Explicit observation/provenance ledger JSONL path.",
    )
    parser.add_argument(
        "--targets",
        required=True,
        help="Explicit search-target YAML path.",
    )
    parser.add_argument(
        "--events",
        required=True,
        help="Explicit research event JSONL path.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Append observations and create eligible READY_SHADOW targets.",
    )
    args = parser.parse_args(argv)

    input_paths = [Path(value).resolve() for value in args.inputs]
    destination_paths = [
        Path(args.ledger).resolve(),
        Path(args.targets).resolve(),
        Path(args.events).resolve(),
    ]

    if len(set(destination_paths)) != len(destination_paths):
        parser.error("--ledger, --targets, and --events must be different paths.")

    if set(input_paths) & set(destination_paths):
        parser.error("Input files must not also be destination files.")

    # Validate every input before either planning or applying.
    records = _load_discovery_jsonl(args.inputs)

    common_paths = {
        "ledger_file": args.ledger,
        "target_file": args.targets,
        "event_file": args.events,
    }

    if args.apply:
        report = ingest_records(records, **common_paths)
        report.update({
            "mode": "APPLY",
            "plan_only": False,
            "files_modified": True,
        })
    else:
        report = plan_records(records, **common_paths)
        report["mode"] = "PLAN_ONLY"

    report["input_files"] = [str(path) for path in input_paths]
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
