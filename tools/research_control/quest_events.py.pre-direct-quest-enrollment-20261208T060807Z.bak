#!/usr/bin/env python3
"""Append and validate branch-aware, explicitly scoped Quest event ledgers."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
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

    lines = ledger.read_text(encoding="utf-8").splitlines()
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
