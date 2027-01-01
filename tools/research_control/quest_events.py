#!/usr/bin/env python3
"""Append and validate branch-aware, explicitly scoped Quest event ledgers."""

from __future__ import annotations

import argparse
import datetime as dt
if __package__:
    from . import file_lock as fcntl
else:
    import file_lock as fcntl
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "research_control/schemas/quest_event.schema.json"
QUEST_ID_PATTERN = re.compile(r"^QUEST-[A-Z0-9-]{3,100}$")
EVENT_ID_PATTERN = re.compile(r"^QEV-[0-9]{6}$")


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _matches_type(value: Any, expected: str) -> bool:
    types = expected if isinstance(expected, list) else [expected]
    checks = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "null": lambda v: v is None,
    }
    return any(checks[t](value) for t in types)


def validate_schema(value: Any, schema: dict, path: str = "event") -> list[str]:
    errors: list[str] = []
    expected = schema.get("type")

    if expected and not _matches_type(value, expected):
        return [f"{path}: expected {expected}"]

    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for field in schema.get("required", []):
            if field not in value:
                errors.append(f"{path}: missing required field {field}")

        if schema.get("additionalProperties") is False:
            for field in sorted(set(value) - set(properties)):
                errors.append(f"{path}: unknown field {field}")

        for field, field_value in value.items():
            if field in properties:
                errors.extend(
                    validate_schema(
                        field_value, properties[field], f"{path}.{field}"
                    )
                )

    elif isinstance(value, list):
        item_schema = schema.get("items")
        if item_schema:
            for index, item in enumerate(value):
                errors.extend(
                    validate_schema(item, item_schema, f"{path}[{index}]")
                )

    elif isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: value is too short")

        pattern = schema.get("pattern")
        if pattern and not re.fullmatch(pattern, value):
            errors.append(f"{path}: value does not match {pattern}")

        if "enum" in schema and value not in schema["enum"]:
            errors.append(f"{path}: invalid value {value!r}")

        if schema.get("format") == "date":
            try:
                dt.date.fromisoformat(value)
            except ValueError:
                errors.append(f"{path}: invalid ISO date")

    return errors


def validate_event(event: Any) -> list[str]:
    if not isinstance(event, dict):
        return ["event: expected object"]
    return validate_schema(event, load_schema())


def load_history(ledger: Path, quest_id: str) -> list[dict]:
    """Read and replay the complete ledger; reject broken or ambiguous history."""
    if not QUEST_ID_PATTERN.fullmatch(quest_id):
        raise ValueError(f"Invalid Quest ID: {quest_id!r}")

    if not ledger.is_file():
        raise ValueError(f"Quest ledger does not exist: {ledger}")

    return load_history_from_bytes(
        ledger.read_bytes(),
        quest_id,
        ledger_label=str(ledger),
    )


def load_history_from_bytes(
    ledger_bytes: bytes,
    quest_id: str,
    *,
    ledger_label: str = "Quest ledger",
) -> list[dict]:
    """Validate and replay exact ledger bytes without rereading the file."""
    if not QUEST_ID_PATTERN.fullmatch(quest_id):
        raise ValueError(f"Invalid Quest ID: {quest_id!r}")

    if not isinstance(ledger_bytes, bytes):
        raise TypeError("Quest ledger contents must be bytes.")

    try:
        text = ledger_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{ledger_label} is not valid UTF-8.") from exc

    lines = text.splitlines()
    if not lines:
        raise ValueError("Quest ledger is empty; an existing root event is required")

    history: list[dict] = []
    seen: dict[str, dict] = {}

    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            raise ValueError(f"Blank ledger line at {line_number}")

        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON at ledger line {line_number}: {exc}"
            ) from exc

        errors = validate_event(event)
        if errors:
            raise ValueError(
                f"Invalid event at ledger line {line_number}: "
                + "; ".join(errors)
            )

        if event["quest_id"] != quest_id:
            raise ValueError(
                f"Quest mismatch at line {line_number}: "
                f"{event['quest_id']} != {quest_id}"
            )

        event_id = event["event_id"]
        if event_id in seen:
            raise ValueError(f"Duplicate event ID: {event_id}")

        if not history:
            if (
                event["event_type"] != "QUEST_OPENED"
                or event["lineage_role"] != "ROOT_EVENT"
                or event["parent_event_id"] is not None
            ):
                raise ValueError(
                    "First ledger event must be QUEST_OPENED, "
                    "ROOT_EVENT, with a null parent"
                )
        else:
            if event["lineage_role"] != "QUEST_EVENT":
                raise ValueError(
                    f"Only the first event may be ROOT_EVENT: {event_id}"
                )
            if event["event_type"] == "QUEST_OPENED":
                raise ValueError("A Quest may have only one QUEST_OPENED event")

            parent_id = event["parent_event_id"]
            if parent_id is None:
                raise ValueError(
                    f"Non-root event has no parent: {event_id}"
                )
            if parent_id not in seen:
                raise ValueError(
                    f"Parent {parent_id} is missing or does not precede {event_id}"
                )

        seen[event_id] = event
        history.append(event)

    return history


def validate_candidate(event: Any, history: list[dict], quest_id: str) -> None:
    errors = validate_event(event)
    if errors:
        raise ValueError("Invalid Quest event: " + "; ".join(errors))

    if event["quest_id"] != quest_id:
        raise ValueError(
            f"Event Quest ID {event['quest_id']} does not match {quest_id}"
        )

    if event["lineage_role"] != "QUEST_EVENT":
        raise ValueError("New events must use lineage_role QUEST_EVENT")

    if event["event_type"] == "QUEST_OPENED":
        raise ValueError("The Quest root cannot be appended again")

    existing_ids = {item["event_id"] for item in history}
    if event["event_id"] in existing_ids:
        raise ValueError(f"Duplicate event ID: {event['event_id']}")

    parent_id = event["parent_event_id"]
    if parent_id is None:
        raise ValueError("A non-root Quest event must name its parent")

    if parent_id not in existing_ids:
        raise ValueError(f"Parent event does not exist in this Quest: {parent_id}")


def next_event_id(history: list[dict]) -> str:
    """Return the next sequential Quest event ID without modifying history."""
    if not history:
        raise ValueError("Cannot allocate an event ID from empty history")

    highest = 0

    for event in history:
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not EVENT_ID_PATTERN.fullmatch(event_id):
            raise ValueError(f"Invalid Quest event ID: {event_id!r}")

        sequence = int(event_id.removeprefix("QEV-"))
        highest = max(highest, sequence)

    next_sequence = highest + 1
    if next_sequence > 999999:
        raise ValueError("Quest event ID sequence exhausted")

    return f"QEV-{next_sequence:06d}"


def _append_event_locked(event: dict, ledger: Path) -> None:
    """Append an already-validated event; caller must hold the ledger lock."""
    # Refuse to append if the existing JSONL stream is unterminated.
    # Do not silently repair or rewrite historical bytes.
    with ledger.open("rb") as check_handle:
        check_handle.seek(0, os.SEEK_END)
        size = check_handle.tell()
        if size == 0:
            raise ValueError("Quest ledger is empty")
        check_handle.seek(-1, os.SEEK_END)
        if check_handle.read(1) != b"\n":
            raise ValueError(
                "Quest ledger does not end with a newline; "
                "refusing to append"
            )

    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
        )
        handle.flush()
        os.fsync(handle.fileno())


def append_event(event: dict, quest_id: str, ledger: Path) -> None:
    """Validate history and append one event under an exclusive file lock."""
    lock_path = ledger.with_name(ledger.name + ".lock")

    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)
            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)


def append_event_with_generated_id(
    event_fields: dict,
    quest_id: str,
    ledger: Path,
) -> str:
    """Allocate an event ID and append atomically under one exclusive lock.

    All event fields except event_id must be supplied, including an explicit
    parent_event_id. The generated ID is returned after a successful append.
    """
    if not isinstance(event_fields, dict):
        raise ValueError("Event fields must be an object")

    if "event_id" in event_fields:
        raise ValueError("Do not supply event_id when requesting generated ID")

    lock_path = ledger.with_name(ledger.name + ".lock")

    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)
            event_id = next_event_id(history)
            event = dict(event_fields)
            event["event_id"] = event_id

            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
            return event_id
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)



def append_target_creation(
    event_fields: dict,
    quest_id: str,
    ledger: Path,
) -> str:
    """Append or reuse one TARGET_CREATED receipt under the Quest lock.

    target_id is the stable identity for retries. An identical request
    reuses its original receipt; conflicting reuse fails closed.
    Creation does not enroll the target.
    """
    if not isinstance(event_fields, dict):
        raise ValueError("Target creation event fields must be an object")
    if "event_id" in event_fields:
        raise ValueError("Do not supply event_id when requesting generated ID")
    if event_fields.get("event_type") != "TARGET_CREATED":
        raise ValueError("Only TARGET_CREATED events may use this helper")
    if event_fields.get("quest_id") != quest_id:
        raise ValueError("Target creation Quest ID does not match the requested Quest")

    details = event_fields.get("details")
    if not isinstance(details, dict):
        raise ValueError("Target creation details must be an object")

    target_id = details.get("target_id")
    if not isinstance(target_id, str) or not target_id.strip():
        raise ValueError("Target creation requires a non-empty target_id")
    for field in ("research_path", "origin"):
        value = details.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Target creation requires non-empty {field}")

    lock_path = ledger.with_name(ledger.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)
            existing = [
                item for item in history
                if item.get("event_type") == "TARGET_CREATED"
                and isinstance(item.get("details"), dict)
                and item["details"].get("target_id") == target_id
            ]

            if len(existing) > 1:
                raise ValueError(f"Multiple creation receipts exist for target {target_id}")
            if existing:
                prior = dict(existing[0])
                prior.pop("event_id", None)
                if prior != event_fields:
                    raise ValueError(f"Conflicting creation request for target {target_id}")
                return existing[0]["event_id"]

            event = dict(event_fields)
            event_id = next_event_id(history)
            event["event_id"] = event_id
            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
            return event_id
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)


def append_target_enrollment(
    event_fields: dict,
    quest_id: str,
    ledger: Path,
) -> str:
    """Append or reuse one direct TARGET_ENROLLED receipt atomically.

    The semantic duplicate check and append occur under the Quest ledger lock.
    A retry for the same target and creation receipt returns the original event
    ID. Conflicting or duplicate enrollment history fails closed.
    """
    if not isinstance(event_fields, dict):
        raise ValueError("Enrollment event fields must be an object")
    if event_fields.get("event_type") != "TARGET_ENROLLED":
        raise ValueError("Only TARGET_ENROLLED events may use this helper")
    if event_fields.get("quest_id") != quest_id:
        raise ValueError("Enrollment Quest ID does not match the requested Quest")

    details = event_fields.get("details")
    if not isinstance(details, dict):
        raise ValueError("Enrollment details must be an object")

    target_id = details.get("target_id")
    creation_event_id = details.get("target_creation_event_id")
    if not isinstance(target_id, str) or not target_id.strip():
        raise ValueError("Enrollment requires a non-empty target_id")
    if not isinstance(creation_event_id, str) or not creation_event_id.strip():
        raise ValueError("Enrollment requires target_creation_event_id")
    if details.get("membership_kind") != "DIRECT":
        raise ValueError("This helper only records DIRECT membership")
    for field in ("reason", "authorization_basis"):
        value = details.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Enrollment requires non-empty {field}")

    lock_path = ledger.with_name(ledger.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)

            roots = [
                event for event in history
                if event.get("lineage_role") == "ROOT_EVENT"
            ]
            if len(roots) != 1:
                raise ValueError(
                    f"Expected exactly one Quest root event; found {len(roots)}"
                )
            root_id = roots[0]["event_id"]
            creation_events = [
                event for event in history
                if event.get("event_type") == "TARGET_CREATED"
                and isinstance(event.get("details"), dict)
                and event["details"].get("target_id") == target_id
            ]
            if len(creation_events) != 1:
                raise ValueError(
                    f"Expected exactly one creation receipt for {target_id}; "
                    f"found {len(creation_events)}"
                )
            creation_event = creation_events[0]
            if creation_event.get("event_id") != creation_event_id:
                raise ValueError(
                    f"Creation receipt does not match target {target_id}"
                )

            if event_fields.get("parent_event_id") != root_id:
                raise ValueError(
                    "Direct enrollment must be parented to the Quest root event"
                )

            existing = [
                event for event in history
                if event.get("event_type") == "TARGET_ENROLLED"
                and isinstance(event.get("details"), dict)
                and event["details"].get("target_id") == target_id
            ]
            if len(existing) > 1:
                raise ValueError(
                    f"Multiple enrollment receipts already exist for {target_id}"
                )
            if existing:
                prior = existing[0]
                prior_details = prior["details"]
                if (
                    prior_details.get("membership_kind") != "DIRECT"
                    or prior_details.get("target_creation_event_id")
                    != creation_event_id
                    or prior.get("parent_event_id") != root_id
                ):
                    raise ValueError(
                        f"Existing enrollment conflicts with requested enrollment "
                        f"for {target_id}"
                    )
                if not prior_details.get("reason") or not prior_details.get(
                    "authorization_basis"
                ):
                    raise ValueError(
                        f"Existing enrollment basis is incomplete for {target_id}"
                    )
                return prior["event_id"]

            event = dict(event_fields)
            event["event_id"] = next_event_id(history)
            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
            return event["event_id"]
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)



def append_inherited_target_enrollment(
    event_fields: dict,
    quest_id: str,
    ledger: Path,
) -> str:
    """Append or reuse the first inherited enrollment for a target.

    The source target must already belong to this Quest. The first discovery
    path establishes the child's membership and preserves both its original
    creation receipt and the current discovery provenance.
    """
    if not isinstance(event_fields, dict):
        raise ValueError("Inherited enrollment event fields must be an object")
    if "event_id" in event_fields:
        raise ValueError("Do not supply event_id when recording inherited enrollment")
    if event_fields.get("event_type") != "TARGET_ENROLLED":
        raise ValueError("Only TARGET_ENROLLED events may use this helper")
    if event_fields.get("quest_id") != quest_id:
        raise ValueError("Enrollment Quest ID does not match the requested Quest")

    details = event_fields.get("details")
    if not isinstance(details, dict):
        raise ValueError("Inherited enrollment details must be an object")
    if details.get("membership_kind") != "INHERITED":
        raise ValueError("This helper only records INHERITED membership")

    required_strings = (
        "target_id",
        "target_creation_event_id",
        "parent_target_id",
        "parent_enrollment_event_id",
        "execution_event_id",
        "result_artifact_path",
        "result_artifact_sha256",
        "routing_receipt_event_id",
        "source_name",
        "reason",
        "authorization_basis",
    )
    for field in required_strings:
        value = details.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Inherited enrollment requires non-empty {field}")

    target_id = details["target_id"]
    parent_target_id = details["parent_target_id"]
    if target_id == parent_target_id:
        raise ValueError("A target cannot inherit membership from itself")

    if not re.fullmatch(r"[0-9a-f]{64}", details["result_artifact_sha256"]):
        raise ValueError(
            "Inherited enrollment result_artifact_sha256 must be a lowercase SHA256"
        )

    result_index = details.get("result_index")
    if (
        not isinstance(result_index, int)
        or isinstance(result_index, bool)
        or result_index < 0
    ):
        raise ValueError(
            "Inherited enrollment result_index must be a non-negative integer"
        )

    parent_enrollment_id = details["parent_enrollment_event_id"]
    if event_fields.get("parent_event_id") != parent_enrollment_id:
        raise ValueError(
            "Inherited enrollment must be parented to the discovery-parent enrollment"
        )

    lock_path = ledger.with_name(ledger.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)
            by_id = {event["event_id"]: event for event in history}
            positions = {
                event["event_id"]: index for index, event in enumerate(history)
            }

            roots = [
                event for event in history
                if event.get("lineage_role") == "ROOT_EVENT"
            ]
            if len(roots) != 1:
                raise ValueError("Quest history must contain exactly one root event")
            root_id = roots[0]["event_id"]

            def require_enrollment(
                event_id: str,
                expected_target: str,
                ancestry: frozenset = frozenset(),
            ) -> dict:
                if event_id in ancestry:
                    raise ValueError("Circular enrollment ancestry detected")

                enrollment = by_id.get(event_id)
                if not isinstance(enrollment, dict):
                    raise ValueError(
                        f"Referenced parent enrollment does not exist: {event_id}"
                    )

                enrollment_details = enrollment.get("details")
                if (
                    enrollment.get("event_type") != "TARGET_ENROLLED"
                    or not isinstance(enrollment_details, dict)
                    or enrollment_details.get("target_id") != expected_target
                    or enrollment_details.get("membership_kind") not in {
                        "DIRECT", "INHERITED"
                    }
                    or not isinstance(enrollment_details.get("reason"), str)
                    or not enrollment_details["reason"].strip()
                    or not isinstance(
                        enrollment_details.get("authorization_basis"), str
                    )
                    or not enrollment_details["authorization_basis"].strip()
                ):
                    raise ValueError(
                        f"Referenced enrollment is invalid for target {expected_target}"
                    )

                matching = [
                    event for event in history
                    if event.get("event_type") == "TARGET_ENROLLED"
                    and isinstance(event.get("details"), dict)
                    and event["details"].get("target_id") == expected_target
                ]
                if len(matching) != 1:
                    raise ValueError(
                        f"Expected exactly one enrollment for target {expected_target}; "
                        f"found {len(matching)}"
                    )

                kind = enrollment_details["membership_kind"]
                if kind == "DIRECT":
                    if enrollment.get("parent_event_id") != root_id:
                        raise ValueError(
                            f"Direct enrollment {event_id} must descend from "
                            "the Quest root event"
                        )
                else:
                    ancestor_id = enrollment_details.get(
                        "parent_enrollment_event_id"
                    )
                    ancestor_target = enrollment_details.get("parent_target_id")
                    if (
                        not isinstance(ancestor_id, str)
                        or not ancestor_id.strip()
                        or not isinstance(ancestor_target, str)
                        or not ancestor_target.strip()
                        or enrollment.get("parent_event_id") != ancestor_id
                        or positions.get(ancestor_id, float("inf"))
                        >= positions.get(event_id, -1)
                    ):
                        raise ValueError(
                            f"Inherited enrollment {event_id} has invalid "
                            "parent enrollment ancestry"
                        )

                    require_enrollment(
                        ancestor_id,
                        ancestor_target,
                        ancestry | {event_id},
                    )

                return enrollment

            require_enrollment(parent_enrollment_id, parent_target_id)

            requested = dict(event_fields)
            receipt_id = details["routing_receipt_event_id"]
            receipt_matches = [
                event for event in history
                if event.get("event_type") == "TARGET_ENROLLED"
                and isinstance(event.get("details"), dict)
                and event["details"].get("membership_kind") == "INHERITED"
                and event["details"].get("routing_receipt_event_id") == receipt_id
            ]
            if len(receipt_matches) > 1:
                raise ValueError(
                    "Multiple inherited enrollments already reference this routing receipt"
                )
            if receipt_matches:
                prior = dict(receipt_matches[0])
                prior.pop("event_id", None)
                if prior != requested:
                    raise ValueError(
                        "Existing inherited enrollment receipt conflicts with request"
                    )
                return receipt_matches[0]["event_id"]

            existing_target = [
                event for event in history
                if event.get("event_type") == "TARGET_ENROLLED"
                and isinstance(event.get("details"), dict)
                and event["details"].get("target_id") == target_id
            ]
            if existing_target:
                raise ValueError(
                    f"Target {target_id} is already enrolled in this Quest"
                )

            event = dict(event_fields)
            event["event_id"] = next_event_id(history)
            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
            return event["event_id"]
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)


def append_target_lineage(
    event_fields: dict,
    quest_id: str,
    ledger: Path,
) -> str:
    """Append or reuse an additional discovery path for an enrolled target.

    Each lineage event is a direct child of the receiving target's original
    TARGET_ENROLLED event. The integrity auditor verifies the external
    execution, artifact, source-result, and routing-receipt chain.
    """
    if not isinstance(event_fields, dict):
        raise ValueError("Lineage event fields must be an object")
    if "event_id" in event_fields:
        raise ValueError("Do not supply event_id when recording target lineage")
    if event_fields.get("event_type") != "TARGET_LINEAGE_RECORDED":
        raise ValueError("Only TARGET_LINEAGE_RECORDED events may use this helper")
    if event_fields.get("quest_id") != quest_id:
        raise ValueError("Lineage Quest ID does not match the requested Quest")

    details = event_fields.get("details")
    if not isinstance(details, dict):
        raise ValueError("Lineage details must be an object")

    required_strings = (
        "target_id",
        "parent_target_id",
        "target_enrollment_event_id",
        "parent_enrollment_event_id",
        "execution_event_id",
        "result_artifact_path",
        "result_artifact_sha256",
        "routing_receipt_event_id",
        "source_name",
        "reason",
        "authorization_basis",
    )
    for field in required_strings:
        value = details.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Lineage requires non-empty {field}")

    if details["target_id"] == details["parent_target_id"]:
        raise ValueError("A target cannot be its own discovery parent")

    if not re.fullmatch(r"[0-9a-f]{64}", details["result_artifact_sha256"]):
        raise ValueError("Lineage result_artifact_sha256 must be a lowercase SHA256")

    result_index = details.get("result_index")
    if not isinstance(result_index, int) or isinstance(result_index, bool) or result_index < 0:
        raise ValueError("Lineage result_index must be a non-negative integer")

    receiving_enrollment_id = details["target_enrollment_event_id"]
    parent_enrollment_id = details["parent_enrollment_event_id"]
    if receiving_enrollment_id == parent_enrollment_id:
        raise ValueError("Receiving and discovery-parent enrollments must differ")
    if event_fields.get("parent_event_id") != receiving_enrollment_id:
        raise ValueError(
            "Lineage event must be parented to the receiving target's enrollment"
        )

    lock_path = ledger.with_name(ledger.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            history = load_history(ledger, quest_id)
            by_id = {event["event_id"]: event for event in history}
            positions = {
                event.get("event_id"): index
                for index, event in enumerate(history)
            }
            roots = [
                event for event in history
                if event.get("lineage_role") == "ROOT_EVENT"
            ]
            if len(roots) != 1:
                raise ValueError("Quest history must contain exactly one root event")
            root_id = roots[0].get("event_id")

            def require_enrollment(
                event_id: str,
                expected_target: str,
                ancestry: frozenset = frozenset(),
            ) -> dict:
                if event_id in ancestry:
                    raise ValueError("Circular enrollment ancestry detected")

                enrollment = by_id.get(event_id)
                if not isinstance(enrollment, dict):
                    raise ValueError(
                        f"Referenced enrollment does not exist: {event_id}"
                    )

                enrollment_details = enrollment.get("details")
                if (
                    enrollment.get("event_type") != "TARGET_ENROLLED"
                    or not isinstance(enrollment_details, dict)
                    or enrollment_details.get("target_id") != expected_target
                    or enrollment_details.get("membership_kind") not in {
                        "DIRECT", "INHERITED"
                    }
                    or not isinstance(enrollment_details.get("reason"), str)
                    or not enrollment_details["reason"].strip()
                    or not isinstance(
                        enrollment_details.get("authorization_basis"), str
                    )
                    or not enrollment_details["authorization_basis"].strip()
                ):
                    raise ValueError(
                        f"Referenced enrollment is invalid for target {expected_target}"
                    )

                matching = [
                    event for event in history
                    if event.get("event_type") == "TARGET_ENROLLED"
                    and isinstance(event.get("details"), dict)
                    and event["details"].get("target_id") == expected_target
                ]
                if len(matching) != 1:
                    raise ValueError(
                        f"Expected exactly one enrollment for target {expected_target}; "
                        f"found {len(matching)}"
                    )

                kind = enrollment_details["membership_kind"]
                if kind == "DIRECT":
                    if enrollment.get("parent_event_id") != root_id:
                        raise ValueError(
                            f"Direct enrollment {event_id} must descend from "
                            "the Quest root event"
                        )
                else:
                    parent_id = enrollment_details.get(
                        "parent_enrollment_event_id"
                    )
                    parent_target = enrollment_details.get("parent_target_id")
                    parent = by_id.get(parent_id)

                    if (
                        not isinstance(parent_id, str)
                        or not parent_id.strip()
                        or not isinstance(parent_target, str)
                        or not parent_target.strip()
                        or not isinstance(parent, dict)
                        or parent.get("event_type") != "TARGET_ENROLLED"
                        or positions.get(parent_id, float("inf"))
                        >= positions.get(event_id, -1)
                        or enrollment.get("parent_event_id") != parent_id
                    ):
                        raise ValueError(
                            f"Inherited enrollment {event_id} has invalid "
                            "parent enrollment ancestry"
                        )

                    require_enrollment(
                        parent_id,
                        parent_target,
                        ancestry | {event_id},
                    )

                return enrollment

            require_enrollment(receiving_enrollment_id, details["target_id"])
            require_enrollment(parent_enrollment_id, details["parent_target_id"])

            requested = dict(event_fields)
            existing = [
                event for event in history
                if event.get("event_type") == "TARGET_LINEAGE_RECORDED"
                and isinstance(event.get("details"), dict)
                and event["details"].get("routing_receipt_event_id")
                == details["routing_receipt_event_id"]
            ]
            if len(existing) > 1:
                raise ValueError(
                    "Multiple lineage events already reference this routing receipt"
                )
            if existing:
                prior = dict(existing[0])
                prior.pop("event_id", None)
                if prior != requested:
                    raise ValueError(
                        "Existing lineage receipt conflicts with requested lineage"
                    )
                return existing[0]["event_id"]

            event = dict(event_fields)
            event["event_id"] = next_event_id(history)
            validate_candidate(event, history, quest_id)
            _append_event_locked(event, ledger)
            return event["event_id"]
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)


def find_target_enrollments(
    target_id: str,
    quests_root: Path | None = None,
) -> list[dict]:
    """Find explicit Quest memberships for a target across valid Quest ledgers.

    Every discovered ledger is replay-validated. A malformed ledger fails the
    lookup closed rather than allowing incomplete membership conclusions.
    """
    if not isinstance(target_id, str) or not target_id.strip():
        raise ValueError("Target membership lookup requires a non-empty target_id")

    root = Path(quests_root) if quests_root is not None else (
        ROOT / "research_queue" / "quests"
    )
    if not root.is_dir():
        return []

    matches = []
    for quest_dir in sorted(root.iterdir(), key=lambda item: item.name):
        if not quest_dir.is_dir():
            continue
        if not QUEST_ID_PATTERN.fullmatch(quest_dir.name):
            continue

        ledger = quest_dir / "events.jsonl"
        if not ledger.exists():
            raise ValueError(
                f"Quest directory is missing its events.jsonl ledger: {quest_dir}"
            )
        if not ledger.is_file():
            raise ValueError(f"Quest ledger is not a regular file: {ledger}")

        try:
            ledger.resolve().relative_to(root.resolve())
        except ValueError as exc:
            raise ValueError(
                f"Quest ledger resolves outside the Quest root: {ledger}"
            ) from exc

        history = load_history(ledger, quest_dir.name)
        for event in history:
            details = event.get("details")
            if (
                event.get("event_type") == "TARGET_ENROLLED"
                and isinstance(details, dict)
                and details.get("target_id") == target_id
            ):
                matches.append({
                    "quest_id": quest_dir.name,
                    "ledger": ledger,
                    "event": event,
                })

    return matches


def default_ledger(quest_id: str) -> Path:
    if not QUEST_ID_PATTERN.fullmatch(quest_id):
        raise ValueError(f"Invalid Quest ID: {quest_id!r}")
    return ROOT / "research_queue/quests" / quest_id / "events.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quest-id", required=True)
    parser.add_argument("event_json", help="Path to a JSON event file")
    parser.add_argument("--ledger-path", type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate history and candidate without appending",
    )
    args = parser.parse_args()

    try:
        ledger = args.ledger_path or default_ledger(args.quest_id)
        event = json.loads(Path(args.event_json).read_text(encoding="utf-8"))
        history = load_history(ledger, args.quest_id)
        validate_candidate(event, history, args.quest_id)

        if args.dry_run:
            print(
                f"VALID {event['event_id']} "
                f"-> {ledger} (no changes made)"
            )
            return 0

        append_event(event, args.quest_id, ledger)
        print(f"APPENDED {event['event_id']} -> {ledger}")
        return 0

    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"REFUSING: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
