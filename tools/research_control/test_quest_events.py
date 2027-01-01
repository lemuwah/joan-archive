import json

import pytest

from tools.research_control import quest_events as events


QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


def root_event():
    return {
        "event_id": "QEV-000001",
        "quest_id": QUEST_ID,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-24",
        "actor": "Test",
        "description": "Test Quest opened",
    }


def child_event(parent_id="QEV-000001"):
    return {
        "quest_id": QUEST_ID,
        "event_type": "RESEARCH_RUN_STARTED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_id,
        "recorded_on": "2026-12-24",
        "actor": "Test",
        "description": "Test research run started",
    }


@pytest.fixture
def ledger(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text(
        json.dumps(root_event()) + "\n",
        encoding="utf-8",
    )
    return path


def test_valid_history_loads(ledger):
    history = events.load_history(ledger, QUEST_ID)

    assert len(history) == 1
    assert history[0]["event_id"] == "QEV-000001"


def test_malformed_json_is_rejected():
    with pytest.raises(ValueError):
        events.load_history_from_bytes(
            b'{"event_id": invalid}\n',
            QUEST_ID,
        )


def test_duplicate_event_ids_are_rejected(ledger):
    duplicate = dict(root_event())
    ledger.write_text(
        json.dumps(root_event()) + "\n"
        + json.dumps(duplicate) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        events.load_history(ledger, QUEST_ID)


def test_missing_parent_is_rejected(ledger):
    child = child_event("QEV-999999")
    child["event_id"] = "QEV-000002"
    ledger.write_text(
        json.dumps(root_event()) + "\n"
        + json.dumps(child) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        events.load_history(ledger, QUEST_ID)


def test_truncated_final_line_is_rejected(ledger):
    with ledger.open("ab") as handle:
        handle.write(b'{"event_id":')

    with pytest.raises(ValueError):
        events.load_history(ledger, QUEST_ID)


def test_candidate_with_wrong_quest_is_rejected(ledger):
    history = events.load_history(ledger, QUEST_ID)
    candidate = child_event()
    candidate["event_id"] = "QEV-000002"
    candidate["quest_id"] = "QUEST-OTHER"

    with pytest.raises(ValueError):
        events.validate_candidate(candidate, history, QUEST_ID)


def test_candidate_with_missing_parent_is_rejected(ledger):
    history = events.load_history(ledger, QUEST_ID)
    candidate = child_event("QEV-999999")
    candidate["event_id"] = "QEV-000002"

    with pytest.raises(ValueError):
        events.validate_candidate(candidate, history, QUEST_ID)


def test_next_event_id_advances_without_mutating_history(ledger):
    history = events.load_history(ledger, QUEST_ID)
    original = list(history)

    assert events.next_event_id(history) == "QEV-000002"
    assert history == original


def test_next_event_id_rejects_empty_history():
    with pytest.raises(ValueError):
        events.next_event_id([])


def test_generated_event_append_preserves_history(ledger):
    event_id = events.append_event_with_generated_id(
        child_event(),
        QUEST_ID,
        ledger,
    )

    history = events.load_history(ledger, QUEST_ID)

    assert event_id == "QEV-000002"
    assert len(history) == 2
    assert history[0]["event_id"] == "QEV-000001"
    assert history[1]["event_id"] == "QEV-000002"
    assert history[1]["parent_event_id"] == "QEV-000001"


def test_generated_event_append_refuses_unterminated_history(ledger):
    original = ledger.read_bytes()
    ledger.write_bytes(original.rstrip(b"\n"))

    with pytest.raises(ValueError):
        events.append_event_with_generated_id(
            child_event(),
            QUEST_ID,
            ledger,
        )

    assert ledger.read_bytes() == original.rstrip(b"\n")
from tools.research_control import quest_events as events


def target_created_fields(target_id="TARGET-001"):
    return {
        "quest_id": QUEST_ID,
        "event_type": "TARGET_CREATED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-27",
        "actor": "Test",
        "description": "Research target created",
        "details": {
            "target_id": target_id,
            "research_path": "Test documentary research trail",
            "origin": "Test question",
        },
    }


def enrollment_fields(
    target_id="TARGET-001",
    creation_event_id="QEV-000002",
):
    return {
        "quest_id": QUEST_ID,
        "event_type": "TARGET_ENROLLED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-27",
        "actor": "Test",
        "description": "Research target enrolled",
        "details": {
            "target_id": target_id,
            "target_creation_event_id": creation_event_id,
            "membership_kind": "DIRECT",
            "reason": "Test enrollment",
            "authorization_basis": "Quest research scope",
        },
    }


def test_direct_enrollment_rejects_missing_creation_receipt(ledger):
    with pytest.raises(ValueError):
        events.append_target_enrollment(
            enrollment_fields(),
            QUEST_ID,
            ledger,
        )


def test_direct_enrollment_rejects_unrelated_creation_receipt(ledger):
    events.append_event_with_generated_id(
        target_created_fields("TARGET-OTHER"),
        QUEST_ID,
        ledger,
    )

    with pytest.raises(ValueError):
        events.append_target_enrollment(
            enrollment_fields(
                target_id="TARGET-001",
                creation_event_id="QEV-000002",
            ),
            QUEST_ID,
            ledger,
        )


def test_direct_enrollment_accepts_matching_creation_receipt(ledger):
    creation_id = events.append_event_with_generated_id(
        target_created_fields(),
        QUEST_ID,
        ledger,
    )

    enrollment_id = events.append_target_enrollment(
        enrollment_fields(creation_event_id=creation_id),
        QUEST_ID,
        ledger,
    )

    assert enrollment_id == "QEV-000003"


def test_direct_enrollment_retry_reuses_existing_receipt(ledger):
    creation_id = events.append_event_with_generated_id(
        target_created_fields(),
        QUEST_ID,
        ledger,
    )

    first_id = events.append_target_enrollment(
        enrollment_fields(creation_event_id=creation_id),
        QUEST_ID,
        ledger,
    )
    second_id = events.append_target_enrollment(
        enrollment_fields(creation_event_id=creation_id),
        QUEST_ID,
        ledger,
    )

    assert first_id == second_id
    assert len(events.load_history(ledger, QUEST_ID)) == 3


def test_target_creation_appends_generated_receipt(ledger):
    event_id = events.append_target_creation(
        target_created_fields(), QUEST_ID, ledger
    )

    history = events.load_history(ledger, QUEST_ID)
    assert event_id == "QEV-000002"
    assert history[-1]["event_type"] == "TARGET_CREATED"
    assert history[-1]["details"]["target_id"] == "TARGET-001"


def test_target_creation_retry_reuses_original_receipt(ledger):
    fields = target_created_fields()
    first_id = events.append_target_creation(fields, QUEST_ID, ledger)
    second_id = events.append_target_creation(fields, QUEST_ID, ledger)

    assert first_id == second_id == "QEV-000002"
    assert len(events.load_history(ledger, QUEST_ID)) == 2


def test_target_creation_rejects_conflicting_reuse_of_target_id(ledger):
    events.append_target_creation(target_created_fields(), QUEST_ID, ledger)
    conflicting = target_created_fields()
    conflicting["details"]["research_path"] = "A different research trail"

    with pytest.raises(ValueError):
        events.append_target_creation(conflicting, QUEST_ID, ledger)


def test_target_creation_rejects_missing_required_detail(ledger):
    fields = target_created_fields()
    del fields["details"]["origin"]

    with pytest.raises(ValueError):
        events.append_target_creation(fields, QUEST_ID, ledger)


def test_target_creation_rejects_missing_parent_event(ledger):
    fields = target_created_fields()
    fields["parent_event_id"] = "QEV-999999"

    with pytest.raises(ValueError):
        events.append_target_creation(fields, QUEST_ID, ledger)
