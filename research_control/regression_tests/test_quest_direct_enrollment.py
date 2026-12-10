from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "research_control"))

from quest_events import (  # noqa: E402
    append_event_with_generated_id,
    append_target_enrollment,
    append_inherited_target_enrollment,
    append_target_lineage,
    load_history,
)


QUEST_ID = "QUEST-TEST-DIRECT-ENROLLMENT"


def make_ledger(path: Path) -> Path:
    root = {
        "event_id": "QEV-000001",
        "quest_id": QUEST_ID,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-08",
        "actor": "test",
        "description": "Temporary test Quest root.",
    }
    path.write_text(json.dumps(root) + "\n", encoding="utf-8")
    return path


def enrollment_fields(
    target_id: str = "ST-test-target",
    creation_event_id: str = "EVT-aaaaaaaaaaaa",
) -> dict:
    return {
        "quest_id": QUEST_ID,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-08",
        "actor": "test_steward",
        "description": "Test direct target enrollment.",
        "details": {
            "membership_kind": "DIRECT",
            "target_id": target_id,
            "target_creation_event_id": creation_event_id,
            "reason": "Generated during an explicitly scoped test run.",
            "authorization_basis": "Explicit Quest ID supplied to the test.",
        },
    }


def test_direct_enrollment_is_appended_and_retry_reuses_receipt(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    fields = enrollment_fields()

    first_id = append_target_enrollment(fields, QUEST_ID, ledger)
    second_id = append_target_enrollment(fields, QUEST_ID, ledger)

    assert first_id == "QEV-000002"
    assert second_id == first_id
    history = load_history(ledger, QUEST_ID)
    enrollments = [e for e in history if e["event_type"] == "TARGET_ENROLLED"]
    assert len(enrollments) == 1


def test_conflicting_creation_receipt_fails_closed(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    append_target_enrollment(enrollment_fields(), QUEST_ID, ledger)

    conflicting = enrollment_fields(creation_event_id="EVT-bbbbbbbbbbbb")
    with pytest.raises(ValueError, match="conflicts"):
        append_target_enrollment(conflicting, QUEST_ID, ledger)


def test_wrong_parent_is_rejected(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    fields = enrollment_fields()
    fields["parent_event_id"] = "QEV-999999"

    with pytest.raises(ValueError, match="Quest root"):
        append_target_enrollment(fields, QUEST_ID, ledger)


def test_missing_enrollment_basis_is_rejected(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    fields = enrollment_fields()
    fields["details"]["authorization_basis"] = ""

    with pytest.raises(ValueError, match="authorization_basis"):
        append_target_enrollment(fields, QUEST_ID, ledger)


def inherited_enrollment_fields(
    *,
    receipt_id: str = "EVT-routing-receipt-inherited-001",
    parent_enrollment_id: str = "QEV-000002",
    parent_target_id: str = "ST-discovery-parent",
    target_id: str = "ST-inherited-child",
) -> dict:
    return {
        "quest_id": QUEST_ID,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_enrollment_id,
        "recorded_on": "2026-12-08",
        "actor": "test_steward",
        "description": "Enroll a child through an enrolled discovery parent.",
        "details": {
            "membership_kind": "INHERITED",
            "target_id": target_id,
            "target_creation_event_id": "EVT-original-child-creation",
            "parent_target_id": parent_target_id,
            "parent_enrollment_event_id": parent_enrollment_id,
            "execution_event_id": "EVT-execution-001",
            "result_artifact_path": "research_queue/test-results/result.json",
            "result_artifact_sha256": "a" * 64,
            "routing_receipt_event_id": receipt_id,
            "source_name": "Library of Congress",
            "result_index": 0,
            "reason": "Discovered through an enrolled parent target.",
            "authorization_basis": "Explicit parent-target Quest membership.",
        },
    }


def test_inherited_enrollment_appends_and_retry_reuses_receipt(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    append_target_enrollment(
        enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
        QUEST_ID,
        ledger,
    )
    fields = inherited_enrollment_fields()

    first_id = append_inherited_target_enrollment(fields, QUEST_ID, ledger)
    second_id = append_inherited_target_enrollment(fields, QUEST_ID, ledger)

    assert first_id == "QEV-000003"
    assert second_id == first_id
    history = load_history(ledger, QUEST_ID)
    enrollments = [
        event for event in history
        if event["event_type"] == "TARGET_ENROLLED"
    ]
    assert len(enrollments) == 2
    child = next(
        event for event in enrollments
        if event["details"]["target_id"] == "ST-inherited-child"
    )
    assert child["details"]["target_creation_event_id"] == "EVT-original-child-creation"
    assert child["details"]["routing_receipt_event_id"] == (
        "EVT-routing-receipt-inherited-001"
    )


def test_inherited_enrollment_rejects_already_enrolled_child(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    append_target_enrollment(
        enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
        QUEST_ID,
        ledger,
    )
    fields = inherited_enrollment_fields()
    append_inherited_target_enrollment(fields, QUEST_ID, ledger)

    second_path = inherited_enrollment_fields(
        receipt_id="EVT-routing-receipt-inherited-002"
    )
    before = ledger.read_bytes()
    with pytest.raises(ValueError, match="already enrolled"):
        append_inherited_target_enrollment(second_path, QUEST_ID, ledger)
    assert ledger.read_bytes() == before


def test_inherited_enrollment_rejects_unknown_parent_enrollment(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    fields = inherited_enrollment_fields(parent_enrollment_id="QEV-999999")

    with pytest.raises(ValueError, match="does not exist"):
        append_inherited_target_enrollment(fields, QUEST_ID, ledger)


def test_inherited_enrollment_rejects_parent_enrollment_for_wrong_target(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    append_target_enrollment(
        enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
        QUEST_ID,
        ledger,
    )
    fields = inherited_enrollment_fields(parent_target_id="ST-someone-else")

    with pytest.raises(ValueError, match="invalid for target"):
        append_inherited_target_enrollment(fields, QUEST_ID, ledger)


def test_inherited_enrollment_rejects_conflicting_receipt_reuse(tmp_path):
    ledger = make_ledger(tmp_path / "events.jsonl")
    append_target_enrollment(
        enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
        QUEST_ID,
        ledger,
    )
    append_inherited_target_enrollment(
        inherited_enrollment_fields(), QUEST_ID, ledger
    )
    conflicting = inherited_enrollment_fields()
    conflicting["details"]["result_index"] = 1

    with pytest.raises(ValueError, match="conflicts"):
        append_inherited_target_enrollment(conflicting, QUEST_ID, ledger)


def enrolled_pair(path: Path, receiving_kind: str = "DIRECT") -> Path:
    ledger = make_ledger(path)

    if receiving_kind == "DIRECT":
        append_target_enrollment(
            enrollment_fields("ST-receiving-target", "EVT-receiving-create"),
            QUEST_ID,
            ledger,
        )
        append_target_enrollment(
            enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
            QUEST_ID,
            ledger,
        )
    elif receiving_kind == "INHERITED":
        append_target_enrollment(
            enrollment_fields("ST-discovery-parent", "EVT-parent-create"),
            QUEST_ID,
            ledger,
        )
        append_event_with_generated_id(
            {
                "quest_id": QUEST_ID,
                "event_type": "TARGET_ENROLLED",
                "lineage_role": "QUEST_EVENT",
                "parent_event_id": "QEV-000002",
                "recorded_on": "2026-12-08",
                "actor": "test_steward",
                "description": "Test inherited target enrollment.",
                "details": {
                    "membership_kind": "INHERITED",
                    "target_id": "ST-receiving-target",
                    "parent_target_id": "ST-discovery-parent",
                    "parent_enrollment_event_id": "QEV-000002",
                    "reason": "Discovered through an enrolled parent target.",
                    "authorization_basis": "Explicit Quest scope in test.",
                },
            },
            QUEST_ID,
            ledger,
        )
    else:
        raise ValueError(f"Unsupported test membership kind: {receiving_kind}")

    return ledger


def lineage_fields(
    *,
    receipt_id: str = "EVT-routing-receipt-001",
    target_enrollment_id: str = "QEV-000002",
    parent_enrollment_id: str = "QEV-000003",
    parent_event_id: str | None = None,
) -> dict:
    return {
        "quest_id": QUEST_ID,
        "event_type": "TARGET_LINEAGE_RECORDED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_event_id or target_enrollment_id,
        "recorded_on": "2026-12-08",
        "actor": "test_steward",
        "description": "Record an additional discovery path.",
        "details": {
            "target_id": "ST-receiving-target",
            "parent_target_id": "ST-discovery-parent",
            "target_enrollment_event_id": target_enrollment_id,
            "parent_enrollment_event_id": parent_enrollment_id,
            "execution_event_id": "EVT-execution-001",
            "result_artifact_path": "research_queue/test-results/result.json",
            "result_artifact_sha256": "a" * 64,
            "routing_receipt_event_id": receipt_id,
            "source_name": "Library of Congress",
            "result_index": 0,
            "reason": "A second source path independently discovered this target.",
            "authorization_basis": "Explicit Quest scope in test.",
        },
    }


def test_lineage_appends_under_direct_enrollment(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    event_id = append_target_lineage(lineage_fields(), QUEST_ID, ledger)

    assert event_id == "QEV-000004"
    history = load_history(ledger, QUEST_ID)
    lineage = [e for e in history if e["event_type"] == "TARGET_LINEAGE_RECORDED"]
    assert len(lineage) == 1
    assert lineage[0]["parent_event_id"] == "QEV-000002"


def test_lineage_retry_reuses_existing_receipt(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    fields = lineage_fields()

    first_id = append_target_lineage(fields, QUEST_ID, ledger)
    second_id = append_target_lineage(fields, QUEST_ID, ledger)

    assert second_id == first_id
    history = load_history(ledger, QUEST_ID)
    assert sum(
        e["event_type"] == "TARGET_LINEAGE_RECORDED" for e in history
    ) == 1


def test_distinct_source_results_create_distinct_lineage_events(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")

    first = lineage_fields(receipt_id="EVT-routing-receipt-001")
    second = lineage_fields(receipt_id="EVT-routing-receipt-002")
    second["details"]["result_index"] = 1
    second["details"]["source_name"] = "Internet Archive"

    first_id = append_target_lineage(first, QUEST_ID, ledger)
    second_id = append_target_lineage(second, QUEST_ID, ledger)

    assert first_id != second_id
    history = load_history(ledger, QUEST_ID)
    lineage = [e for e in history if e["event_type"] == "TARGET_LINEAGE_RECORDED"]
    assert len(lineage) == 2
    assert {e["parent_event_id"] for e in lineage} == {"QEV-000002"}


def test_lineage_accepts_inherited_receiving_target(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl", "INHERITED")
    fields = lineage_fields(
        target_enrollment_id="QEV-000003",
        parent_enrollment_id="QEV-000002",
    )

    event_id = append_target_lineage(fields, QUEST_ID, ledger)

    assert event_id == "QEV-000004"
    history = load_history(ledger, QUEST_ID)
    lineage = [e for e in history if e["event_type"] == "TARGET_LINEAGE_RECORDED"]
    assert len(lineage) == 1
    assert lineage[0]["parent_event_id"] == "QEV-000003"


def test_lineage_rejects_unknown_parent_enrollment(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    fields = lineage_fields(parent_enrollment_id="QEV-999999")

    with pytest.raises(ValueError, match="does not exist"):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_wrong_event_parent(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    fields = lineage_fields(parent_event_id="QEV-000003")

    with pytest.raises(ValueError, match="parented to the receiving"):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_conflicting_reuse_of_routing_receipt(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    first = lineage_fields()
    append_target_lineage(first, QUEST_ID, ledger)

    conflicting = lineage_fields()
    conflicting["details"]["result_index"] = 1

    with pytest.raises(ValueError, match="conflicts"):
        append_target_lineage(conflicting, QUEST_ID, ledger)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("result_index", True, "result_index"),
        ("result_index", -1, "result_index"),
        ("result_artifact_sha256", "not-a-hash", "SHA256"),
        ("source_name", "", "source_name"),
    ],
)
def test_lineage_rejects_malformed_provenance_fields(
    tmp_path, field, value, message
):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    fields = lineage_fields()
    fields["details"][field] = value

    with pytest.raises(ValueError, match=message):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_self_parent_without_appending(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl")
    fields = lineage_fields()
    fields["details"]["parent_target_id"] = "ST-receiving-target"
    fields["details"]["parent_enrollment_event_id"] = "QEV-000002"

    before = ledger.read_bytes()
    with pytest.raises(ValueError, match="own discovery parent"):
        append_target_lineage(fields, QUEST_ID, ledger)

    assert ledger.read_bytes() == before


def rewrite_ledger_event(ledger: Path, event_id: str, update) -> None:
    history = [
        json.loads(line)
        for line in ledger.read_text(encoding="utf-8").splitlines()
    ]
    matches = [event for event in history if event["event_id"] == event_id]
    assert len(matches) == 1
    update(matches[0])
    ledger.write_text(
        "".join(json.dumps(event) + "\n" for event in history),
        encoding="utf-8",
    )


def test_lineage_rejects_inherited_enrollment_with_root_parent(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl", "INHERITED")

    rewrite_ledger_event(
        ledger,
        "QEV-000003",
        lambda event: event.update(parent_event_id="QEV-000001"),
    )

    fields = lineage_fields(
        target_enrollment_id="QEV-000003",
        parent_enrollment_id="QEV-000002",
    )

    with pytest.raises(ValueError, match="parent enrollment ancestry"):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_missing_inherited_parent_enrollment(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl", "INHERITED")

    def remove_parent(event):
        event["details"]["parent_enrollment_event_id"] = "QEV-999999"
        event["parent_event_id"] = "QEV-999999"

    rewrite_ledger_event(ledger, "QEV-000003", remove_parent)

    fields = lineage_fields(
        target_enrollment_id="QEV-000003",
        parent_enrollment_id="QEV-000002",
    )

    with pytest.raises(ValueError, match="Parent .* is missing or does not precede"):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_inherited_parent_enrollment_for_wrong_target(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl", "INHERITED")

    rewrite_ledger_event(
        ledger,
        "QEV-000003",
        lambda event: event["details"].update(
            parent_target_id="ST-not-the-parent"
        ),
    )

    fields = lineage_fields(
        target_enrollment_id="QEV-000003",
        parent_enrollment_id="QEV-000002",
    )

    with pytest.raises(ValueError, match="invalid for target"):
        append_target_lineage(fields, QUEST_ID, ledger)


def test_lineage_rejects_circular_inherited_enrollment_ancestry(tmp_path):
    ledger = enrolled_pair(tmp_path / "events.jsonl", "INHERITED")

    def make_first_enrollment_inherited(event):
        event["parent_event_id"] = "QEV-000003"
        event["details"].update({
            "membership_kind": "INHERITED",
            "parent_target_id": "ST-receiving-target",
            "parent_enrollment_event_id": "QEV-000003",
        })

    rewrite_ledger_event(
        ledger,
        "QEV-000002",
        make_first_enrollment_inherited,
    )

    fields = lineage_fields(
        target_enrollment_id="QEV-000003",
        parent_enrollment_id="QEV-000002",
    )

    with pytest.raises(ValueError, match="Parent .* is missing or does not precede"):
        append_target_lineage(fields, QUEST_ID, ledger)
