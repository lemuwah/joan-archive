#!/usr/bin/env python3
"""Append-only publication safety assessments for Joan Archive."""

from __future__ import annotations

import fcntl
import hashlib
import importlib.util
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = (
    ROOT / "research_control/schemas/publication_safety_assessment.schema.json"
)
EVIDENCE_SCHEMA_PATH = (
    ROOT / "research_control/schemas/evidence_event.schema.json"
)

EVENT_ID = re.compile(r"^PUBSAFE-EVT-[0-9a-f]{12}$")
ASSESSMENT_ID = re.compile(r"^PUBSAFE-[0-9a-f]{12}$")
INTERPRETATION_EVENT_ID = re.compile(r"^INT-EVT-[0-9a-f]{12}$")
INTERPRETATION_ID = re.compile(r"^INT-[0-9a-f]{12}$")
EVIDENCE_ID = re.compile(r"^EVID-[0-9]{6}$")

SAFE_SOURCE_CLASSES = {
    "PUBLIC_WORK",
    "PUBLIC_RECORD",
    "HISTORICAL_RECORD",
}
HARD_WITHHOLD_FLAGS = {
    "LIVING_PERSON",
    "IDENTIFIABLE_DESCENDANT",
    "PRIVATE_INFORMATION",
    "RESTRICTED_SOURCE",
}
REVIEW_FLAGS = {
    "INDIGENOUS_COMMUNITY_KNOWLEDGE",
    "THIRD_PARTY_RIGHTS_UNCLEAR",
    "OTHER",
}
FIELD_OUTCOMES = {"SAFE", "REVIEW_REQUIRED", "WITHHELD"}
OUTCOMES = {"AUTO_SAFE", "HUMAN_REVIEW_REQUIRED", "WITHHELD"}

# Only these interpretation fields may be assessed for public projection.
FIELD_MAP = {
    "interpretation.summary": "interpretation",
    "interpretation.reason": "reason",
    "interpretation.supporting_basis": "supporting_basis",
    "interpretation.contradicting_basis": "contradicting_basis",
    "interpretation.alternatives": "alternative_interpretations",
    "interpretation.uncertainty": "uncertainty",
    "interpretation.next_test": "next_test",
}

_APPEND_EVENT_PATH = ROOT / "research_control/tools/append_event.py"
_SPEC = importlib.util.spec_from_file_location(
    "joan_archive_safety_schema_validator",
    _APPEND_EVENT_PATH,
)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load shared schema validator.")
_APPEND_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_APPEND_MODULE)

_INTERPRETATION_PATH = ROOT / "tools/research_control/interpretation_events.py"
_INTERPRETATION_SPEC = importlib.util.spec_from_file_location(
    "joan_archive_safety_interpretation_events",
    _INTERPRETATION_PATH,
)
if _INTERPRETATION_SPEC is None or _INTERPRETATION_SPEC.loader is None:
    raise RuntimeError("Could not load interpretation history engine.")
_INTERPRETATION_MODULE = importlib.util.module_from_spec(
    _INTERPRETATION_SPEC
)
_INTERPRETATION_SPEC.loader.exec_module(_INTERPRETATION_MODULE)


def _schema_errors(record: dict) -> list[str]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return _APPEND_MODULE.validate(record, schema)


def _read_records(ledger: Path) -> list[dict]:
    if not ledger.exists():
        return []
    records = []
    for number, line in enumerate(
        ledger.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid safety history JSON at line {number}: {exc}"
            ) from exc
        if not isinstance(item, dict):
            raise ValueError(
                f"Safety history line {number} is not an object."
            )
        records.append(item)
    return records


@contextmanager
def _locked_ledgers(*ledgers: Path):
    paths = {
        Path(item).with_name(Path(item).name + ".lock")
        for item in ledgers
    }
    handles = []
    try:
        for path in sorted(paths, key=lambda item: str(item.resolve())):
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = path.open("a", encoding="utf-8")
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            handles.append(handle)
        yield
    finally:
        for handle in reversed(handles):
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            finally:
                handle.close()


def canonical_content(
    interpretation: dict,
    content_scope: list[str],
) -> dict:
    """Build the exact allowlisted payload covered by a digest."""
    if not isinstance(content_scope, list) or not content_scope:
        raise ValueError("Content scope must be a non-empty list.")
    if len(content_scope) != len(set(content_scope)):
        raise ValueError("Content scope contains duplicate fields.")

    unknown = set(content_scope) - set(FIELD_MAP)
    if unknown:
        raise ValueError(
            "Content scope contains non-allowlisted fields: "
            + ", ".join(sorted(unknown))
        )

    fields = {}
    for scope_name in sorted(content_scope):
        source_field = FIELD_MAP[scope_name]
        if source_field not in interpretation:
            raise ValueError(
                f"Scoped interpretation field is missing: {source_field}"
            )
        fields[scope_name] = interpretation[source_field]

    return {
        "interpretation_id": interpretation["interpretation_id"],
        "interpretation_event_id": interpretation["event_id"],
        "status": interpretation["new_status"],
        "timestamp": interpretation["timestamp"],
        "content_scope": sorted(content_scope),
        "fields": fields,
    }


def calculate_content_digest(
    interpretation: dict,
    content_scope: list[str],
) -> str:
    payload = canonical_content(interpretation, content_scope)
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _validate_record(record: dict) -> None:
    if not isinstance(record, dict):
        raise ValueError("Safety assessment must be an object.")
    errors = _schema_errors(record)
    if errors:
        raise ValueError(
            "Invalid safety assessment: " + "; ".join(errors)
        )

    if not EVENT_ID.fullmatch(record["event_id"]):
        raise ValueError("Invalid safety event ID.")
    if not ASSESSMENT_ID.fullmatch(record["assessment_id"]):
        raise ValueError("Invalid assessment ID.")
    if not INTERPRETATION_ID.fullmatch(record["interpretation_id"]):
        raise ValueError("Invalid interpretation ID.")
    if not INTERPRETATION_EVENT_ID.fullmatch(
        record["interpretation_event_id"]
    ):
        raise ValueError("Invalid interpretation event ID.")

    scope = record["content_scope"]
    if not isinstance(scope, list) or not scope:
        raise ValueError("Content scope must be a non-empty list.")
    if len(scope) != len(set(scope)):
        raise ValueError("Content scope contains duplicate fields.")
    if set(scope) - set(FIELD_MAP):
        raise ValueError("Content scope contains fields outside the allowlist.")

    assessments = record["field_assessments"]
    if not isinstance(assessments, list):
        raise ValueError("Field assessments must be a list.")
    assessed_fields = [item.get("field") for item in assessments]
    if len(assessed_fields) != len(set(assessed_fields)):
        raise ValueError("Duplicate field assessments are not allowed.")
    if set(assessed_fields) != set(scope):
        raise ValueError(
            "Field assessments must match content_scope exactly."
        )
    for item in assessments:
        if set(item) != {"field", "outcome", "reason", "evidence_refs"}:
            raise ValueError("Invalid field assessment shape.")
        if item["outcome"] not in FIELD_OUTCOMES:
            raise ValueError("Unknown field assessment outcome.")
        if not item["reason"].strip():
            raise ValueError("Field assessment reason must not be empty.")
        refs = item["evidence_refs"]
        if not isinstance(refs, list) or len(refs) != len(set(refs)):
            raise ValueError("Field evidence references must be a unique list.")

    flags = record["sensitivity_flags"]
    if len(flags) != len(set(flags)):
        raise ValueError("Duplicate sensitivity flags are not allowed.")
    if "NONE" in flags and len(flags) != 1:
        raise ValueError("NONE cannot be combined with sensitivity flags.")

    if record["source_class"] not in {
        "PUBLIC_WORK", "PUBLIC_RECORD", "HISTORICAL_RECORD",
        "PRIVATE_CORRESPONDENCE", "PRIVATE_RESEARCH_PACKET", "UNKNOWN",
    }:
        raise ValueError("Unknown source class.")

    if record["rights_status"] not in {
        "CLEAR_FOR_SCOPE", "PERMISSION_REQUIRED", "UNCLEAR",
        "NOT_APPLICABLE",
    }:
        raise ValueError("Unknown rights status.")

    if not record["overall_reason"].strip():
        raise ValueError("Overall assessment reason must not be empty.")


def _evidence_events(ledger: Path) -> dict[str, dict]:
    """Load and schema-validate evidence events by canonical ID."""
    records = _read_records(Path(ledger))
    schema = json.loads(EVIDENCE_SCHEMA_PATH.read_text(encoding="utf-8"))
    events = {}

    for number, item in enumerate(records, 1):
        errors = _APPEND_MODULE.validate(item, schema)
        if errors:
            raise ValueError(
                f"Invalid evidence record {number}: " + "; ".join(errors)
            )

        evidence_id = item.get("evidence_id")
        if not isinstance(evidence_id, str) or not EVIDENCE_ID.fullmatch(
            evidence_id
        ):
            raise ValueError(
                f"Evidence ledger record {number} has an invalid evidence ID."
            )
        if evidence_id in events:
            raise ValueError(f"Duplicate evidence ID: {evidence_id}")
        events[evidence_id] = item

    return events


def _validate_evidence_references(
    record: dict,
    evidence_events: dict[str, dict],
) -> None:
    """Require every safety reference to resolve to an evidence event."""
    references = list(record["source_refs"])
    references.extend(record["rights_evidence_refs"])
    references.extend(record["sensitivity_basis_refs"])

    for assessment in record["field_assessments"]:
        references.extend(assessment["evidence_refs"])

    for reference in references:
        if not isinstance(reference, str) or not EVIDENCE_ID.fullmatch(
            reference
        ):
            raise ValueError(
                f"Safety reference is not a canonical evidence ID: {reference!r}"
            )
        if reference not in evidence_events:
            raise ValueError(
                f"Referenced evidence event does not exist: {reference}"
            )


def _validate_interpretation_evidence_links(
    record: dict,
    interpretation: dict,
) -> None:
    """Require source and field evidence to belong to this interpretation."""
    interpretation_evidence = set(interpretation["evidence_refs"])

    for reference in record["source_refs"]:
        if reference not in interpretation_evidence:
            raise ValueError(
                f"Source evidence {reference} is not linked to the "
                "referenced interpretation event."
            )

    for assessment in record["field_assessments"]:
        for reference in assessment["evidence_refs"]:
            if reference not in interpretation_evidence:
                raise ValueError(
                    f"Field evidence {reference} for "
                    f"{assessment['field']} is not linked to the "
                    "referenced interpretation event."
                )


def _derive_outcome(
    record: dict,
    evidence_events: dict[str, dict],
) -> str:
    flags = set(record["sensitivity_flags"])
    field_outcomes = {
        item["outcome"] for item in record["field_assessments"]
    }

    if (
        record["source_class"] in {
            "PRIVATE_CORRESPONDENCE",
            "PRIVATE_RESEARCH_PACKET",
            "UNKNOWN",
        }
        or record["rights_status"] == "PERMISSION_REQUIRED"
        or flags & HARD_WITHHOLD_FLAGS
        or "WITHHELD" in field_outcomes
    ):
        return "WITHHELD"

    if (
        record["source_class"] not in SAFE_SOURCE_CLASSES
        # NOT_APPLICABLE remains review-only until a dedicated,
        # structured rights assessment can establish that determination.
        or record["rights_status"] in {
            "UNCLEAR", "CLEAR_FOR_SCOPE", "NOT_APPLICABLE"
        }
        or flags & REVIEW_FLAGS
        or "REVIEW_REQUIRED" in field_outcomes
    ):
        return "HUMAN_REVIEW_REQUIRED"

    all_references = list(record["source_refs"])
    all_references.extend(record["rights_evidence_refs"])
    all_references.extend(record["sensitivity_basis_refs"])
    for assessment in record["field_assessments"]:
        all_references.extend(assessment["evidence_refs"])

    review_statuses = {
        "LOCATED_UNREAD", "SOURCE_MISMATCH", "CONFLICT"
    }
    if any(
        evidence_events[reference]["source_status"] in review_statuses
        for reference in all_references
    ):
        return "HUMAN_REVIEW_REQUIRED"

    if (
        record["rights_status"] == "NOT_APPLICABLE"
        and not record["rights_evidence_refs"]
    ):
        return "HUMAN_REVIEW_REQUIRED"

    active_flags = flags - {"NONE"}
    if active_flags and not record["sensitivity_basis_refs"]:
        return "HUMAN_REVIEW_REQUIRED"

    for assessment in record["field_assessments"]:
        if (
            assessment["outcome"] == "SAFE"
            and assessment["field"] != "interpretation.next_test"
            and not assessment["evidence_refs"]
        ):
            return "HUMAN_REVIEW_REQUIRED"

    if record["rights_status"] not in {
        "CLEAR_FOR_SCOPE", "NOT_APPLICABLE",
    }:
        return "HUMAN_REVIEW_REQUIRED"

    if field_outcomes != {"SAFE"}:
        return "HUMAN_REVIEW_REQUIRED"

    return "AUTO_SAFE"


def _interpretation_events(ledger: Path) -> tuple[list[dict], dict[str, dict]]:
    history = _INTERPRETATION_MODULE.load_history(ledger)
    return history, {item["event_id"]: item for item in history}


def _validate_interpretation_reference(
    record: dict,
    interpretation_events: dict[str, dict],
) -> dict:
    event = interpretation_events.get(record["interpretation_event_id"])
    if event is None:
        raise ValueError("Referenced interpretation event does not exist.")
    if event["interpretation_id"] != record["interpretation_id"]:
        raise ValueError("Interpretation ID does not match referenced event.")
    return event


def _validate_history(
    records: list[dict],
    interpretation_ledger: Path,
    evidence_ledger: Path,
) -> dict[str, dict]:
    _, interpretation_events = _interpretation_events(
        Path(interpretation_ledger)
    )
    evidence_events = _evidence_events(Path(evidence_ledger))
    latest: dict[str, dict] = {}
    seen_events = set()

    for index, record in enumerate(records, 1):
        try:
            _validate_record(record)
            interpretation = _validate_interpretation_reference(
                record, interpretation_events
            )
            _validate_evidence_references(record, evidence_events)
            _validate_interpretation_evidence_links(record, interpretation)
            expected_digest = calculate_content_digest(
                interpretation, record["content_scope"]
            )
            if record["content_digest"] != expected_digest:
                raise ValueError("Content digest does not match exact content.")
            derived = _derive_outcome(record, evidence_events)
            if record["new_outcome"] != derived:
                raise ValueError(
                    f"Declared outcome {record['new_outcome']} does not "
                    f"match derived outcome {derived}."
                )
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(
                f"Invalid safety history event {index}: {exc}"
            ) from exc

        event_id = record["event_id"]
        assessment_id = record["assessment_id"]
        if event_id in seen_events:
            raise ValueError(f"Duplicate safety event ID: {event_id}")
        seen_events.add(event_id)

        previous = latest.get(assessment_id)
        if previous is None:
            if record["action"] != "ASSESSMENT_RECORDED":
                raise ValueError("First assessment event must be recorded.")
            if record["previous_event_id"] != "":
                raise ValueError("First assessment must have no predecessor.")
            if record["previous_outcome"] != "NONE":
                raise ValueError("First assessment must use outcome NONE.")
        else:
            if record["interpretation_id"] != previous["interpretation_id"]:
                raise ValueError("Assessment cannot change interpretation ID.")
            if record["previous_event_id"] != previous["event_id"]:
                raise ValueError("Assessment predecessor is not the latest event.")
            if record["previous_outcome"] != previous["new_outcome"]:
                raise ValueError("Previous outcome does not match history.")
            if record["action"] != "REASSESSED":
                raise ValueError("Successor assessment must use REASSESSED.")

        latest[assessment_id] = record

    # A single assessment history per interpretation prevents parallel
    # decision histories from bypassing a prior WITHHELD assessment.
    owners = {}
    for assessment_id, event in latest.items():
        interpretation_id = event["interpretation_id"]
        if interpretation_id in owners and owners[interpretation_id] != assessment_id:
            raise ValueError(
                "Multiple assessment histories exist for one interpretation."
            )
        owners[interpretation_id] = assessment_id

    return latest


def load_history(
    ledger: Path,
    interpretation_ledger: Path,
    evidence_ledger: Path,
) -> list[dict]:
    records = _read_records(Path(ledger))
    _validate_history(
        records, Path(interpretation_ledger), Path(evidence_ledger)
    )
    return records


def current_state(
    ledger: Path,
    interpretation_ledger: Path,
    evidence_ledger: Path,
) -> dict[str, dict]:
    records = load_history(ledger, interpretation_ledger, evidence_ledger)
    return _validate_history(
        records, Path(interpretation_ledger), Path(evidence_ledger)
    )


def append_assessment(
    record: dict,
    ledger: Path,
    interpretation_ledger: Path,
    evidence_ledger: Path,
) -> None:
    ledger = Path(ledger)
    interpretation_ledger = Path(interpretation_ledger)
    evidence_ledger = Path(evidence_ledger)
    _validate_record(record)

    with _locked_ledgers(ledger, interpretation_ledger, evidence_ledger):
        records = _read_records(ledger)
        latest = _validate_history(
            records, interpretation_ledger, evidence_ledger
        )
        if any(item["event_id"] == record["event_id"] for item in records):
            raise ValueError("Duplicate safety event ID.")

        interpretation_history, interpretation_events = (
            _interpretation_events(interpretation_ledger)
        )
        interpretation = _validate_interpretation_reference(
            record, interpretation_events
        )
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
            raise ValueError("Assessment must reference latest interpretation.")

        evidence_events = _evidence_events(evidence_ledger)
        _validate_evidence_references(record, evidence_events)
        _validate_interpretation_evidence_links(record, interpretation)
        digest = calculate_content_digest(
            interpretation, record["content_scope"]
        )
        if record["content_digest"] != digest:
            raise ValueError("Content digest does not match exact content.")

        derived = _derive_outcome(record, evidence_events)
        if record["new_outcome"] != derived:
            raise ValueError(
                f"Declared outcome does not match derived outcome {derived}."
            )

        previous = latest.get(record["assessment_id"])
        if previous is None:
            if record["action"] != "ASSESSMENT_RECORDED":
                raise ValueError("First event must use ASSESSMENT_RECORDED.")
            if record["previous_event_id"] != "":
                raise ValueError("First event must have empty predecessor.")
            if record["previous_outcome"] != "NONE":
                raise ValueError("First event must use previous_outcome NONE.")
            if any(
                item["interpretation_id"] == record["interpretation_id"]
                for item in records
            ):
                raise ValueError(
                    "Interpretation already has an assessment history."
                )
        else:
            if record["interpretation_id"] != previous["interpretation_id"]:
                raise ValueError("Assessment cannot change interpretation ID.")
            if record["previous_event_id"] != previous["event_id"]:
                raise ValueError("Assessment must reference latest predecessor.")
            if record["previous_outcome"] != previous["new_outcome"]:
                raise ValueError("Previous outcome does not match predecessor.")
            if record["action"] != "REASSESSED":
                raise ValueError("Successor event must use REASSESSED.")

        encoded = (
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")
        ledger.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            ledger, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644
        )
        try:
            with os.fdopen(descriptor, "ab", closefd=False) as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            os.close(descriptor)


def is_currently_safe(
    event_id: str,
    assessment_id: str,
    ledger: Path,
    interpretation_ledger: Path,
    evidence_ledger: Path,
) -> bool:
    """Check current AUTO_SAFE status and interpretation freshness only."""
    try:
        with _locked_ledgers(
            Path(ledger), Path(interpretation_ledger), Path(evidence_ledger)
        ):
            history = load_history(
                ledger, interpretation_ledger, evidence_ledger
            )
            latest = _validate_history(
                history, Path(interpretation_ledger), Path(evidence_ledger)
            )
            record = next(
                (
                    item for item in history
                    if item["event_id"] == event_id
                    and item["assessment_id"] == assessment_id
                ),
                None,
            )
            if record is None:
                return False
            current = latest.get(assessment_id)
            if current is None or current["event_id"] != event_id:
                return False
            if current["new_outcome"] != "AUTO_SAFE":
                return False
            interpretation_history = _INTERPRETATION_MODULE.load_history(
                Path(interpretation_ledger)
            )
            latest_interpretation = next(
                (
                    item for item in reversed(interpretation_history)
                    if item["interpretation_id"] == current["interpretation_id"]
                ),
                None,
            )
            return (
                latest_interpretation is not None
                and latest_interpretation["event_id"]
                == current["interpretation_event_id"]
            )
    except (ValueError, OSError, KeyError, TypeError):
        return False
