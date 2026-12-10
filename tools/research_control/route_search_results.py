#!/usr/bin/env python3
"""
Route verified executor-artifact results into READY_SHADOW child targets.

Search results remain leads, not proof. Every routed lead retains its
source-specific artifact provenance and receives an append-only routing
receipt linked to the execution event.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "tools" / "multi_agent_daily"))
sys.path.insert(0, str(ROOT / "tools" / "research_control"))

import orchestrate
from event_spine import record_event
from quest_events import (
    append_inherited_target_enrollment,
    append_target_lineage,
    find_target_enrollments,
    load_history,
)


def _resolve_path(value: str | Path) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


def _read_events(event_file: str | Path) -> list[dict]:
    path = Path(event_file)
    if not path.is_file():
        raise FileNotFoundError(f"Execution event ledger is missing: {path}")

    events = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid event JSON at {path}:{line_number}"
                ) from exc
            if not isinstance(event, dict):
                raise ValueError(
                    f"Invalid event object at {path}:{line_number}"
                )
            events.append(event)
    return events


def _routing_occurrence_key(
    *,
    execution_event_id: str,
    artifact_sha256: str,
    source_name: str,
    result_index: int,
    target_id: str,
) -> str:
    identity = {
        "execution_event_id": execution_event_id,
        "artifact_sha256": artifact_sha256,
        "source_name": source_name,
        "result_index": result_index,
        "target_id": target_id,
    }
    encoded = json.dumps(
        identity,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return "ROUTE-" + hashlib.sha256(encoded).hexdigest()


def _verify_execution(
    *,
    artifact: dict,
    artifact_path: Path,
    artifact_sha256: str,
    source_target: dict,
    event_file: str | Path,
) -> str:
    execution_event_id = artifact.get("event_id")
    if not isinstance(execution_event_id, str) or not execution_event_id:
        raise ValueError("ROUTING_REQUIRES_EXECUTION_EVENT_ID")

    if artifact.get("target_id") != source_target.get("target_id"):
        raise ValueError("EXECUTOR_ARTIFACT_TARGET_MISMATCH")

    matching = [
        event for event in _read_events(event_file)
        if event.get("event_id") == execution_event_id
    ]
    if len(matching) != 1:
        raise ValueError("EXECUTION_EVENT_MISSING_OR_AMBIGUOUS")

    event = matching[0]
    if event.get("action") != "SEARCH_TARGET_EXECUTED":
        raise ValueError("PARENT_EVENT_IS_NOT_SEARCH_TARGET_EXECUTED")

    if event.get("target") != source_target.get("target_id"):
        raise ValueError("EXECUTION_EVENT_TARGET_MISMATCH")

    event_artifact = event.get("evidence")
    if not isinstance(event_artifact, str) or not event_artifact:
        raise ValueError("EXECUTION_EVENT_HAS_NO_ARTIFACT_REFERENCE")

    if _resolve_path(event_artifact) != artifact_path:
        raise ValueError("EXECUTION_EVENT_ARTIFACT_PATH_MISMATCH")

    if event.get("result") != artifact.get("result_status"):
        raise ValueError("EXECUTION_EVENT_RESULT_STATUS_MISMATCH")

    if event.get("status") != artifact.get("execution_status"):
        raise ValueError("EXECUTION_EVENT_STATUS_MISMATCH")

    return execution_event_id


def route_search_result(
    *,
    result: dict | None = None,
    source_target: dict,
    target_file: str | Path,
    event_file: str | Path,
    source_reference: dict,
) -> dict:
    """
    Verify an executor artifact, route successful source-specific records,
    and append one routing receipt for every generated child target.

    `result` is retained as a compatibility argument for callers, but the
    artifact on disk is authoritative.
    """
    if source_reference.get("source_kind") != "EXECUTOR_RESULT_ARTIFACT":
        raise ValueError("ROUTING_SOURCE_KIND_INVALID")

    required = ("artifact_path", "artifact_sha256", "execution_event_id")
    missing = [key for key in required if key not in source_reference]
    if missing:
        raise ValueError(f"ROUTING_SOURCE_REFERENCE_INCOMPLETE: {missing}")

    artifact_path = _resolve_path(source_reference["artifact_path"])
    if not artifact_path.is_file():
        raise FileNotFoundError(f"ROUTING_ARTIFACT_MISSING: {artifact_path}")

    artifact_bytes = artifact_path.read_bytes()
    artifact_sha256 = hashlib.sha256(artifact_bytes).hexdigest()
    if artifact_sha256 != source_reference["artifact_sha256"]:
        raise ValueError("ROUTING_ARTIFACT_HASH_MISMATCH")

    artifact = json.loads(artifact_bytes.decode("utf-8"))
    if not isinstance(artifact, dict):
        raise ValueError("ROUTING_ARTIFACT_MUST_BE_JSON_OBJECT")

    execution_event_id = _verify_execution(
        artifact=artifact,
        artifact_path=artifact_path,
        artifact_sha256=artifact_sha256,
        source_target=source_target,
        event_file=event_file,
    )

    if source_reference["execution_event_id"] != execution_event_id:
        raise ValueError("ROUTING_SOURCE_REFERENCE_EVENT_MISMATCH")

    if artifact.get("result_status") not in {"FOUND", "PARTIAL"}:
        return {
            "generated": [],
            "deferred": [],
            "generated_provenance": [],
            "routing_receipts": [],
            "reason": "No successful source results are available to route.",
        }

    source_results = artifact.get("source_results")
    if not isinstance(source_results, dict):
        raise ValueError("ROUTING_REQUIRES_SOURCE_SPECIFIC_RESULTS")

    leads: list[dict] = []
    person_slots = source_target.get("person_slots") or []
    record_families = source_target.get("record_families") or []
    name_variants = source_target.get("name_variants") or []

    person = person_slots[0] if person_slots else ""
    lens = record_families[0] if record_families else "search_result_breadcrumb"

    for source_name, source_record in source_results.items():
        if not isinstance(source_record, dict):
            raise ValueError(f"INVALID_SOURCE_RESULT_RECORD: {source_name}")

        # A failed source is not a negative result and must not create leads.
        if source_record.get("error") is not None:
            continue

        records = source_record.get("results")
        if not isinstance(records, list):
            raise ValueError(f"INVALID_SOURCE_RESULTS_LIST: {source_name}")

        for result_index, record in enumerate(records):
            if not isinstance(record, dict):
                continue

            source_identifier = record.get("url") or record.get("record_id") or ""
            if not source_identifier:
                continue

            reference = {
                "source_kind": "EXECUTOR_RESULT_ARTIFACT",
                "artifact_path": str(artifact_path.relative_to(ROOT))
                if artifact_path.is_relative_to(ROOT)
                else str(artifact_path),
                "artifact_sha256": artifact_sha256,
                "source_name": source_name,
                "result_index": result_index,
                "execution_event_id": execution_event_id,
            }

            leads.append({
                "person_name": person,
                "lens": lens,
                "query": artifact.get("query", ""),
                "status": artifact.get("result_status", ""),
                "result": record,
                "breadcrumb_event": execution_event_id,
                "source_target_id": source_target.get("target_id", ""),
                "name_variants": name_variants,
                "source_reference": reference,
            })

    if not leads:
        return {
            "generated": [],
            "deferred": [],
            "generated_provenance": [],
            "routing_receipts": [],
            "reason": (
                "No successful structured source results contained "
                "durable source identifiers."
            ),
        }

    routed = orchestrate.generate_search_targets(
        leads=leads,
        origin_event=execution_event_id,
        laws=source_target.get("laws") or [],
        target_file=target_file,
        event_file=event_file,
    )

    existing_receipts = {}

    for event in _read_events(event_file):
        if event.get("action") != "SEARCH_RESULT_ROUTED":
            continue

        scope = event.get("search_scope")
        if not isinstance(scope, dict):
            continue

        key = scope.get("occurrence_key")
        if not key:
            continue

        if key in existing_receipts:
            raise ValueError(
                "ROUTING_RECEIPT_OCCURRENCE_AMBIGUOUS"
            )

        existing_receipts[key] = event

    receipts = []

    for provenance in routed["generated_provenance"]:
        reference = provenance.get("source_reference")
        if not isinstance(reference, dict):
            raise ValueError("GENERATED_TARGET_SOURCE_PROVENANCE_MISSING")

        target_id = provenance["target_id"]

        occurrence_key = _routing_occurrence_key(
            execution_event_id=execution_event_id,
            artifact_sha256=reference["artifact_sha256"],
            source_name=reference["source_name"],
            result_index=reference["result_index"],
            target_id=target_id,
        )

        search_scope = {
            "artifact_sha256": reference["artifact_sha256"],
            "artifact_path": reference["artifact_path"],
            "source_name": reference["source_name"],
            "result_index": reference["result_index"],
            "source_target_id": source_target["target_id"],
            "execution_event_id": execution_event_id,
            "occurrence_key": occurrence_key,
        }

        expected_receipt_fields = {
            "agent": "SEARCH_ROUTER",
            "action": "SEARCH_RESULT_ROUTED",
            "target": target_id,
            "laws": source_target.get("laws") or [],
            "search_scope": search_scope,
            "evidence": reference["artifact_path"],
            "result": "SOURCE_LEAD_ROUTED",
            "status": "READY_SHADOW",
            "contradiction": (
                "Search result does not establish identity or historical proof."
            ),
            "next_action": (
                "Inspect the underlying source independently before "
                "attribution or evidentiary use."
            ),
            "parent_event": execution_event_id,
            "event_class": "RESEARCH",
        }

        existing = existing_receipts.get(occurrence_key)

        if existing is not None:
            if any(
                existing.get(field) != expected
                for field, expected in expected_receipt_fields.items()
            ):
                raise ValueError(
                    "ROUTING_RECEIPT_PROVENANCE_MISMATCH"
                )

            receipts.append(existing)
            continue

        receipt = record_event(
            agent="SEARCH_ROUTER",
            action="SEARCH_RESULT_ROUTED",
            target=target_id,
            laws=source_target.get("laws") or [],
            search_scope=search_scope,
            evidence=reference["artifact_path"],
            result="SOURCE_LEAD_ROUTED",
            status="READY_SHADOW",
            contradiction=(
                "Search result does not establish identity or historical proof."
            ),
            next_action=(
                "Inspect the underlying source independently before "
                "attribution or evidentiary use."
            ),
            parent_event=execution_event_id,
            event_class="RESEARCH",
            event_file=event_file,
        )

        existing_receipts[occurrence_key] = receipt
        receipts.append(receipt)

    routed["routing_receipts"] = receipts

    # Only explicit source-target membership propagates Quest scope.
    quest_events = []
    quest_errors = []

    try:
        source_memberships = find_target_enrollments(
            source_target["target_id"]
        )
    except Exception as exc:
        source_memberships = []
        quest_errors.append({
            "stage": "SOURCE_MEMBERSHIP_LOOKUP",
            "source_target_id": source_target["target_id"],
            "error": str(exc),
        })

    canonical_targets = {
        target["target_id"]: target
        for target in routed.get("generated", [])
        if isinstance(target, dict)
        and isinstance(target.get("target_id"), str)
    }

    for provenance, receipt in zip(
        routed["generated_provenance"], receipts
    ):
        reference = provenance.get("source_reference")
        if not isinstance(reference, dict) or not source_memberships:
            continue

        child_id = provenance.get("target_id")
        receipt_id = receipt.get("event_id")
        child_target = canonical_targets.get(child_id)

        if child_id == source_target["target_id"]:
            quest_errors.append({
                "stage": "CHILD_MEMBERSHIP",
                "target_id": child_id,
                "routing_receipt_event_id": receipt_id,
                "error": "A target cannot inherit Quest membership from itself.",
            })
            continue

        if not isinstance(child_target, dict) or not receipt_id:
            quest_errors.append({
                "stage": "CHILD_MEMBERSHIP",
                "target_id": child_id,
                "routing_receipt_event_id": receipt_id,
                "error": "Canonical child target or routing receipt is missing.",
            })
            continue

        for membership in source_memberships:
            quest_id = membership["quest_id"]
            ledger = Path(membership["ledger"])
            source_enrollment = membership["event"]
            source_enrollment_id = source_enrollment["event_id"]

            try:
                creation_event_id = orchestrate._target_creation_event_id(
                    child_target, Path(event_file)
                )
                history = load_history(ledger, quest_id)

                child_enrollments = [
                    event for event in history
                    if event.get("event_type") == "TARGET_ENROLLED"
                    and isinstance(event.get("details"), dict)
                    and event["details"].get("target_id") == child_id
                ]
                if len(child_enrollments) > 1:
                    raise ValueError(
                        f"Multiple Quest enrollments already exist for {child_id}"
                    )

                common = {
                    "target_id": child_id,
                    "parent_target_id": source_target["target_id"],
                    "parent_enrollment_event_id": source_enrollment_id,
                    "execution_event_id": reference["execution_event_id"],
                    "result_artifact_path": reference["artifact_path"],
                    "result_artifact_sha256": reference["artifact_sha256"],
                    "routing_receipt_event_id": receipt_id,
                    "source_name": reference["source_name"],
                    "result_index": reference["result_index"],
                    "reason": (
                        "This target was discovered through a search result "
                        "from a target explicitly enrolled in this Quest."
                    ),
                    "authorization_basis": (
                        "The source target has explicit membership in this "
                        "Quest. Inherited membership records research scope "
                        "only; it does not authorize publication, restricted "
                        "access, contact, spending, or execution."
                    ),
                }

                # A retry of an existing lineage event reuses its exact
                # original fields, including its original recorded_on value.
                prior_lineage = [
                    event for event in history
                    if event.get("event_type") == "TARGET_LINEAGE_RECORDED"
                    and isinstance(event.get("details"), dict)
                    and event["details"].get("routing_receipt_event_id")
                    == receipt_id
                ]

                if len(prior_lineage) > 1:
                    raise ValueError(
                        "Multiple lineage events reference this routing receipt"
                    )

                if prior_lineage:
                    prior_fields = dict(prior_lineage[0])
                    prior_fields.pop("event_id", None)
                    quest_event_id = append_target_lineage(
                        prior_fields, quest_id, ledger
                    )
                    quest_event_type = "TARGET_LINEAGE_RECORDED"

                elif not child_enrollments:
                    fields = {
                        "quest_id": quest_id,
                        "event_type": "TARGET_ENROLLED",
                        "lineage_role": "QUEST_EVENT",
                        "parent_event_id": source_enrollment_id,
                        "recorded_on": dt.date.today().isoformat(),
                        "actor": "stewie_public_steward",
                        "description": (
                            "Enroll a discovered target through an explicitly "
                            "Quest-scoped source target."
                        ),
                        "details": {
                            **common,
                            "membership_kind": "INHERITED",
                            "target_creation_event_id": creation_event_id,
                        },
                    }
                    quest_event_id = append_inherited_target_enrollment(
                        fields, quest_id, ledger
                    )
                    quest_event_type = "TARGET_ENROLLED"

                else:
                    receiving = child_enrollments[0]
                    receiving_details = receiving["details"]

                    # The first inherited discovery may be retried. Reuse
                    # its exact event rather than creating another lineage.
                    if (
                        receiving_details.get("membership_kind") == "INHERITED"
                        and receiving_details.get("routing_receipt_event_id")
                        == receipt_id
                    ):
                        prior_fields = dict(receiving)
                        prior_fields.pop("event_id", None)
                        quest_event_id = append_inherited_target_enrollment(
                            prior_fields, quest_id, ledger
                        )
                        quest_event_type = "TARGET_ENROLLED"
                    else:
                        fields = {
                            "quest_id": quest_id,
                            "event_type": "TARGET_LINEAGE_RECORDED",
                            "lineage_role": "QUEST_EVENT",
                            "parent_event_id": receiving["event_id"],
                            "recorded_on": dt.date.today().isoformat(),
                            "actor": "stewie_public_steward",
                            "description": (
                                "Record an additional independent discovery "
                                "path for an enrolled Quest target."
                            ),
                            "details": {
                                **common,
                                "target_enrollment_event_id": receiving["event_id"],
                            },
                        }
                        quest_event_id = append_target_lineage(
                            fields, quest_id, ledger
                        )
                        quest_event_type = "TARGET_LINEAGE_RECORDED"

                quest_events.append({
                    "quest_id": quest_id,
                    "event_id": quest_event_id,
                    "event_type": quest_event_type,
                    "target_id": child_id,
                    "routing_receipt_event_id": receipt_id,
                })

            except Exception as exc:
                quest_errors.append({
                    "stage": "QUEST_MEMBERSHIP_PROPAGATION",
                    "quest_id": quest_id,
                    "target_id": child_id,
                    "routing_receipt_event_id": receipt_id,
                    "error": str(exc),
                })

    routed["quest_propagation_events"] = quest_events
    routed["quest_propagation_errors"] = quest_errors
    return routed


if __name__ == "__main__":
    raise SystemExit(
        "This module is a library component; use route_search_result()."
    )
