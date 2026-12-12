#!/usr/bin/env python3
"""Append-only publication decisions for the Joan Archive."""

from __future__ import annotations

import fcntl
from contextlib import contextmanager
import importlib.util
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCHEMA_PATH = (
    ROOT / "research_control/schemas/publication_decision_event.schema.json"
)

EVENT_ID = re.compile(r"^PUB-EVT-[0-9a-f]{12}$")
DECISION_ID = re.compile(r"^PUBDEC-[0-9a-f]{12}$")

CLASSIFICATIONS = {
    "AUTO_PUBLIC",
    "HUMAN_REVIEW_REQUIRED",
    "APPROVED_FOR_PUBLICATION",
    "WITHHELD",
    "WITHDRAWN",
}

_APPEND_EVENT_PATH = ROOT / "research_control/tools/append_event.py"
_SPEC = importlib.util.spec_from_file_location(
    "joan_archive_publication_schema_validator",
    _APPEND_EVENT_PATH,
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load the shared schema validator.")

_APPEND_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_APPEND_MODULE)

_INTERPRETATION_MODULE_PATH = (
    ROOT / "tools/research_control/interpretation_events.py"
)
_INTERPRETATION_SPEC = importlib.util.spec_from_file_location(
    "joan_archive_publication_interpretation_events",
    _INTERPRETATION_MODULE_PATH,
)
if _INTERPRETATION_SPEC is None or _INTERPRETATION_SPEC.loader is None:
    raise RuntimeError("Could not load the interpretation history engine.")

_INTERPRETATION_MODULE = importlib.util.module_from_spec(
    _INTERPRETATION_SPEC
)
_INTERPRETATION_SPEC.loader.exec_module(_INTERPRETATION_MODULE)


@contextmanager
def _locked_ledgers(*ledgers: Path):
    """Lock ledger sidecars in deterministic order."""
    lock_paths = {
        Path(ledger).with_name(Path(ledger).name + ".lock")
        for ledger in ledgers
    }
    handles = []
    try:
        for lock_path in sorted(lock_paths, key=lambda item: str(item.resolve())):
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            handle = lock_path.open("a", encoding="utf-8")
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            handles.append(handle)
        yield
    finally:
        for handle in reversed(handles):
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            finally:
                handle.close()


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
                f"Invalid publication history at line "
                f"{line_number}: {exc}"
            ) from exc

        if not isinstance(record, dict):
            raise ValueError(
                f"Publication history line {line_number} is not an object."
            )

        records.append(record)

    return records


def _interpretation_events(ledger: Path) -> dict[str, dict]:
    """Load validated interpretation history indexed by event ID."""
    history = _INTERPRETATION_MODULE.load_history(ledger)
    return {record["event_id"]: record for record in history}


def _validate_event(record: dict) -> None:
    if not isinstance(record, dict):
        raise ValueError("Publication decision must be an object.")

    errors = _schema_errors(record)
    if errors:
        raise ValueError(
            "Invalid publication decision: " + "; ".join(errors)
        )

    if not EVENT_ID.fullmatch(record["event_id"]):
        raise ValueError("Invalid publication event_id.")

    if not DECISION_ID.fullmatch(record["decision_id"]):
        raise ValueError("Invalid publication decision_id.")


def _validate_interpretation_reference(
    record: dict,
    interpretation_events: dict[str, dict],
) -> None:
    event_id = record["interpretation_event_id"]
    interpretation = interpretation_events.get(event_id)

    if interpretation is None:
        raise ValueError(
            f"Publication decision references missing interpretation "
            f"event {event_id}."
        )

    if interpretation["interpretation_id"] != record["interpretation_id"]:
        raise ValueError(
            "Publication decision interpretation_id does not match "
            "the referenced interpretation event."
        )


def _validate_approval(record: dict) -> None:
    classification = record["new_classification"]
    action = record["action"]
    approval = record["approval"]

    if classification == "APPROVED_FOR_PUBLICATION":
        if action != "APPROVAL_GRANTED":
            raise ValueError(
                "APPROVED_FOR_PUBLICATION requires APPROVAL_GRANTED."
            )
        if record["provenance"]["actor_type"] != "HUMAN":
            raise ValueError("Publication approval requires HUMAN provenance.")
        if not approval["approval_reference"].strip():
            raise ValueError("Approval reference must not be empty.")
        if not approval["approved_by"].strip():
            raise ValueError("Approval decision-maker must not be empty.")
        if approval["content_digest"] != record["content_digest"]:
            raise ValueError("Approval digest does not match decision digest.")
        if approval["content_scope"] != record["content_scope"]:
            raise ValueError("Approval scope does not match decision scope.")
        return

    if action == "APPROVAL_GRANTED":
        raise ValueError("APPROVAL_GRANTED must set APPROVED_FOR_PUBLICATION.")

    if (
        approval["approval_reference"] != ""
        or approval["approved_by"] != ""
        or approval["content_digest"] != ""
        or approval["content_scope"] != []
    ):
        raise ValueError(
            "Non-approved events must not carry approval metadata."
        )

def _validate_transition(
    record: dict,
    previous: dict | None,
) -> None:
    action = record["action"]
    classification = record["new_classification"]

    if classification not in CLASSIFICATIONS:
        raise ValueError("Unknown publication classification.")

    if previous is None:
        if action != "CLASSIFICATION_RECORDED":
            raise ValueError("First event must use CLASSIFICATION_RECORDED.")
        if record["previous_event_id"] != "":
            raise ValueError("First event must have an empty predecessor.")
        if record["previous_classification"] != "NONE":
            raise ValueError("First event must use previous status NONE.")
        if classification in {"WITHDRAWN", "APPROVED_FOR_PUBLICATION"}:
            raise ValueError(
                "A decision cannot begin withdrawn or already approved."
            )
        return

    if previous["new_classification"] == "WITHDRAWN":
        raise ValueError(
            "Withdrawn decisions are closed. Use a new decision_id "
            "for a fresh assessment."
        )

    if record["previous_event_id"] != previous["event_id"]:
        raise ValueError("Event does not reference its immediate predecessor.")

    if record["previous_classification"] != previous["new_classification"]:
        raise ValueError("Previous classification does not match history.")

    if action == "CLASSIFICATION_RECORDED":
        raise ValueError("CLASSIFICATION_RECORDED is only valid initially.")

    if action == "APPROVAL_GRANTED":
        if previous["new_classification"] != "HUMAN_REVIEW_REQUIRED":
            raise ValueError("Approval must follow HUMAN_REVIEW_REQUIRED.")
        if record["content_digest"] != previous["content_digest"]:
            raise ValueError("Approval cannot change the reviewed digest.")
        if record["content_scope"] != previous["content_scope"]:
            raise ValueError("Approval cannot change the reviewed scope.")

    elif action == "WITHDRAWAL_RECORDED":
        if classification != "WITHDRAWN":
            raise ValueError("Withdrawal action must set WITHDRAWN.")

    elif action == "REASSESSED":
        if classification in {"APPROVED_FOR_PUBLICATION", "WITHDRAWN"}:
            raise ValueError(
                "Reassessment cannot grant approval or record withdrawal."
            )

    else:
        raise ValueError(f"Unsupported publication action: {action}")

def _validate_history(
    records: list[dict],
    interpretation_ledger: Path,
) -> dict[str, dict]:
    """Validate historical events and return each decision's latest event."""
    interpretation_events = _interpretation_events(Path(interpretation_ledger))
    seen_event_ids = set()
    latest: dict[str, dict] = {}

    for index, record in enumerate(records, 1):
        try:
            _validate_event(record)
            _validate_interpretation_reference(record, interpretation_events)
            _validate_approval(record)
        except (ValueError, KeyError) as exc:
            raise ValueError(
                f"Invalid publication history at event {index}: {exc}"
            ) from exc

        event_id = record["event_id"]
        decision_id = record["decision_id"]

        if event_id in seen_event_ids:
            raise ValueError(f"Duplicate publication event_id: {event_id}")
        seen_event_ids.add(event_id)

        previous = latest.get(decision_id)

        if previous is not None:
            if record["interpretation_id"] != previous["interpretation_id"]:
                raise ValueError(
                    "A decision cannot change its interpretation_id."
                )

        try:
            _validate_transition(record, previous)
        except ValueError as exc:
            raise ValueError(
                f"Invalid transition at event {event_id}: {exc}"
            ) from exc

        latest[decision_id] = record

    return latest

def load_history(
    ledger: Path,
    interpretation_ledger: Path,
) -> list[dict]:
    """Read and validate the complete publication history."""
    records = _read_records(Path(ledger))
    _validate_history(records, Path(interpretation_ledger))
    return records

def current_state(
    ledger: Path,
    interpretation_ledger: Path,
) -> dict[str, dict]:
    """Return the latest event for each decision."""
    records = load_history(ledger, interpretation_ledger)
    return _validate_history(records, Path(interpretation_ledger))

def append_decision(
    record: dict,
    ledger: Path,
    interpretation_ledger: Path,
) -> None:
    """Append a decision after validating both locked histories."""
    ledger = Path(ledger)
    interpretation_ledger = Path(interpretation_ledger)

    _validate_event(record)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    interpretation_ledger.parent.mkdir(parents=True, exist_ok=True)

    with _locked_ledgers(ledger, interpretation_ledger):
        records = _read_records(ledger)
        latest = _validate_history(records, interpretation_ledger)

        if any(item["event_id"] == record["event_id"] for item in records):
            raise ValueError(f"Duplicate event_id: {record['event_id']}")

        interpretation_history = _INTERPRETATION_MODULE.load_history(
            interpretation_ledger
        )
        interpretation_events = {
            item["event_id"]: item for item in interpretation_history
        }
        _validate_interpretation_reference(record, interpretation_events)

        latest_interpretation = next(
            (
                item for item in reversed(interpretation_history)
                if item["interpretation_id"] == record["interpretation_id"]
            ),
            None,
        )
        if (
            latest_interpretation is None
            or latest_interpretation["event_id"]
            != record["interpretation_event_id"]
        ):
            raise ValueError(
                "New publication decisions must reference the latest "
                "interpretation event."
            )

        _validate_approval(record)
        previous = latest.get(record["decision_id"])

        if previous is not None:
            if record["interpretation_id"] != previous["interpretation_id"]:
                raise ValueError(
                    "A decision cannot change its interpretation_id."
                )

        _validate_transition(record, previous)

        encoded = (
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")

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

def is_currently_publishable(
    event_id: str,
    decision_id: str,
    ledger: Path,
    interpretation_ledger: Path,
) -> bool:
    """Check ledger membership, latest decision, and interpretation freshness.

    This is not a content-safety or third-party-rights determination.
    """
    try:
        ledger = Path(ledger)
        interpretation_ledger = Path(interpretation_ledger)

        with _locked_ledgers(ledger, interpretation_ledger):
            history = load_history(ledger, interpretation_ledger)
            latest_by_decision = _validate_history(
                history,
                interpretation_ledger,
            )

            record = next(
                (
                    item for item in history
                    if item["event_id"] == event_id
                    and item["decision_id"] == decision_id
                ),
                None,
            )
            if record is None:
                return False

            latest = latest_by_decision.get(decision_id)
            if latest is None or latest["event_id"] != event_id:
                return False

            interpretation_history = _INTERPRETATION_MODULE.load_history(
                interpretation_ledger
            )
            latest_interpretation = next(
                (
                    item for item in reversed(interpretation_history)
                    if item["interpretation_id"] == record["interpretation_id"]
                ),
                None,
            )

            is_fresh = (
                latest_interpretation is not None
                and latest_interpretation["event_id"]
                == record["interpretation_event_id"]
            )
            if not is_fresh:
                return False

            # Legacy classifications remain readable historical records.
            # Neither AUTO_PUBLIC nor APPROVED_FOR_PUBLICATION authorizes
            # current projection under the new publication policy.
            return False


    except (ValueError, OSError, KeyError, TypeError):
        return False
