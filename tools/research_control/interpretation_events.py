#!/usr/bin/env python3
"""Append-only working interpretation history for Joan Archive."""

from __future__ import annotations

if __package__:
    from . import file_lock as fcntl
else:
    import file_lock as fcntl
import importlib.util
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "research_control/schemas/interpretation_event.schema.json"
DEFAULT_LEDGER = ROOT / "research_control/interpretation_events.jsonl"

EVENT_ID = re.compile(r"^INT-EVT-[0-9a-f]{12}$")
INTERPRETATION_ID = re.compile(r"^INT-[0-9a-f]{12}$")
STATUSES = {"UNRESOLVED", "SUPPORTED", "CONTRADICTED"}

# Reuse the archive's existing structural validator rather than creating
# a second, subtly different implementation of its schema rules.
_APPEND_EVENT_PATH = ROOT / "research_control/tools/append_event.py"
_SPEC = importlib.util.spec_from_file_location(
    "joan_archive_append_event_validator", _APPEND_EVENT_PATH
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load the existing append-event validator.")

_APPEND_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_APPEND_MODULE)


def _schema_errors(record: dict) -> list[str]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return _APPEND_MODULE.validate(record, schema)


def _read_records(ledger: Path) -> list[dict]:
    if not ledger.exists():
        return []

    records = []
    for line_number, line in enumerate(
        ledger.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON in interpretation ledger at line "
                f"{line_number}: {exc}"
            ) from exc

        if not isinstance(record, dict):
            raise ValueError(
                f"Interpretation ledger line {line_number} is not an object."
            )
        records.append(record)

    return records


def _validate_event(record: dict) -> None:
    if not isinstance(record, dict):
        raise ValueError("Interpretation event must be an object.")

    errors = _schema_errors(record)
    if errors:
        raise ValueError("Invalid interpretation event: " + "; ".join(errors))

    if not EVENT_ID.fullmatch(record["event_id"]):
        raise ValueError("Invalid interpretation event_id.")

    if not INTERPRETATION_ID.fullmatch(record["interpretation_id"]):
        raise ValueError("Invalid interpretation_id.")


def _validate_history(records: list[dict]) -> dict[str, dict]:
    """Validate the entire ledger and return each interpretation's latest event."""
    seen_event_ids = set()
    latest: dict[str, dict] = {}

    for index, record in enumerate(records, 1):
        try:
            _validate_event(record)
        except (ValueError, KeyError) as exc:
            raise ValueError(
                f"Invalid existing history at event {index}: {exc}"
            ) from exc

        event_id = record["event_id"]
        interpretation_id = record["interpretation_id"]

        if event_id in seen_event_ids:
            raise ValueError(f"Duplicate event_id in history: {event_id}")
        seen_event_ids.add(event_id)

        previous = latest.get(interpretation_id)

        if previous is None:
            if record["action"] != "ASSESSMENT_RECORDED":
                raise ValueError(
                    f"First event for {interpretation_id} must be "
                    "ASSESSMENT_RECORDED."
                )
            if record["previous_event_id"] != "":
                raise ValueError(
                    f"First event for {interpretation_id} must have "
                    "an empty previous_event_id."
                )
            if record["previous_status"] != "NONE":
                raise ValueError(
                    f"First event for {interpretation_id} must use "
                    "previous_status NONE."
                )
        else:
            if record["previous_event_id"] != previous["event_id"]:
                raise ValueError(
                    f"{event_id} does not reference the immediately "
                    f"preceding event {previous['event_id']}."
                )
            if record["previous_status"] != previous["new_status"]:
                raise ValueError(
                    f"{event_id} previous_status does not match "
                    "the preceding event's new_status."
                )

        if record["action"] == "REOPENED":
            if previous is None:
                raise ValueError("A first event cannot be a reopening.")
            if previous["new_status"] == "UNRESOLVED":
                raise ValueError(
                    "Cannot reopen an interpretation that is already "
                    "UNRESOLVED."
                )
            if record["new_status"] != "UNRESOLVED":
                raise ValueError(
                    "A REOPENED event must set new_status to UNRESOLVED."
                )

        latest[interpretation_id] = record

    return latest


def load_history(ledger: Path = DEFAULT_LEDGER) -> list[dict]:
    """Read and validate the complete append-only event history."""
    ledger = Path(ledger)
    records = _read_records(ledger)
    _validate_history(records)
    return records


def current_state(ledger: Path = DEFAULT_LEDGER) -> dict[str, dict]:
    """Return the latest event for each interpretation, derived by replay."""
    records = load_history(ledger)
    return _validate_history(records)


def append_event(record: dict, ledger: Path = DEFAULT_LEDGER) -> None:
    """Validate and append one event without rewriting existing history."""
    ledger = Path(ledger)
    _validate_event(record)

    ledger.parent.mkdir(parents=True, exist_ok=True)
    lock_path = ledger.with_name(ledger.name + ".lock")

    # Serialize writers so two Stewie processes cannot both validate
    # against the same predecessor and then append competing successors.
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            records = _read_records(ledger)
            latest = _validate_history(records)

            if any(
                existing["event_id"] == record["event_id"]
                for existing in records
            ):
                raise ValueError(
                    f"Duplicate event_id: {record['event_id']}"
                )

            previous = latest.get(record["interpretation_id"])

            if previous is None:
                if record["action"] != "ASSESSMENT_RECORDED":
                    raise ValueError(
                        "First event must use ASSESSMENT_RECORDED."
                    )
                if record["previous_event_id"] != "":
                    raise ValueError(
                        "First event must have an empty previous_event_id."
                    )
                if record["previous_status"] != "NONE":
                    raise ValueError(
                        "First event must use previous_status NONE."
                    )
            else:
                if record["previous_event_id"] != previous["event_id"]:
                    raise ValueError(
                        "Append refused: previous_event_id must identify "
                        "the latest event for this interpretation."
                    )
                if record["previous_status"] != previous["new_status"]:
                    raise ValueError(
                        "Append refused: previous_status does not match "
                        "the latest event."
                    )

            if record["action"] == "REOPENED":
                if previous is None:
                    raise ValueError(
                        "A first event cannot be a reopening."
                    )
                if previous["new_status"] == "UNRESOLVED":
                    raise ValueError(
                        "Cannot reopen an already UNRESOLVED interpretation."
                    )
                if record["new_status"] != "UNRESOLVED":
                    raise ValueError(
                        "A REOPENED event must set new_status to UNRESOLVED."
                    )

            encoded = (
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            ).encode("utf-8")

            # O_APPEND plus the lock prevents competing writers from
            # interleaving records. fsync makes the append durable.
            descriptor = os.open(
                ledger,
                os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                0o644,
            )
            try:
                with os.fdopen(descriptor, "ab", closefd=False) as handle:
                    handle.write(encoded)
                    handle.flush()
                    os.fsync(handle.fileno())
            finally:
                os.close(descriptor)
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
