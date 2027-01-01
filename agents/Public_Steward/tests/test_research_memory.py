import pytest

from agents.Public_Steward import research_memory

import json
from pathlib import Path

from tools.research_control.quest_events import load_history


QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


@pytest.fixture
def quest(tmp_path, monkeypatch):
    root = tmp_path / "research_queue" / "quests" / QUEST_ID
    root.mkdir(parents=True)
    (root / "corrections").mkdir()
    monkeypatch.setattr(research_memory.quest_workbench_writer, "ROOT", tmp_path)

    ledger = root / "events.jsonl"
    root_event = {
        "event_id": "QEV-000001",
        "quest_id": QUEST_ID,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-23",
        "actor": "Test",
        "description": "Test Quest opened",
    }
    ledger.write_text(json.dumps(root_event) + "\n", encoding="utf-8")
    return root, ledger

def test_thinking_entry_routes_to_thinks_workbench(monkeypatch):
    captured = {}

    def fake_append(**kwargs):
        captured.update(kwargs)
        return {"event_id": "QEV-TEST-001", "artifact": kwargs["filename"]}

    monkeypatch.setattr(
        research_memory.quest_workbench_writer,
        "append_workbench",
        fake_append,
    )

    result = research_memory.record_research_memory(
        quest_id="QUEST-JOANE-GREENE-LIFE-001",
        entry_type="THINKING",
        epistemic_status="AI_PROPOSAL",
        body="Investigate the property transaction further.",
        rationale="The current record leaves an unresolved question.",
        source_references=["TEST-SOURCE-001"],
    )

    assert captured["filename"] == "thinks.md"
    assert captured["entry_type"] == "THINKING"
    assert captured["source_references"] == ["TEST-SOURCE-001"]
    assert result["event_id"] == "QEV-TEST-001"


def test_learning_entry_routes_to_learning_workbench(monkeypatch):
    captured = {}

    def fake_append(**kwargs):
        captured.update(kwargs)
        return {"event_id": "QEV-TEST-002", "artifact": kwargs["filename"]}

    monkeypatch.setattr(
        research_memory.quest_workbench_writer,
        "append_workbench",
        fake_append,
    )

    research_memory.record_research_memory(
        quest_id="QUEST-JOANE-GREENE-LIFE-001",
        entry_type="LEARNING",
        epistemic_status="UNRESOLVED",
        body="A failed access route does not establish absence.",
        rationale="Preserve the distinction between inaccessible and searched.",
    )

    assert captured["filename"] == "learning.md"
    assert captured["entry_type"] == "LEARNING"
    assert captured["epistemic_status"] == "UNRESOLVED"


def test_evidentiary_statuses_are_rejected_before_writing(monkeypatch):
    def unexpected_write(**kwargs):
        pytest.fail("Writer must not be called for a rejected status.")

    monkeypatch.setattr(
        research_memory.quest_workbench_writer,
        "append_workbench",
        unexpected_write,
    )

    with pytest.raises(ValueError, match="non-evidentiary"):
        research_memory.record_research_memory(
            quest_id="QUEST-JOANE-GREENE-LIFE-001",
            entry_type="THINKING",
            epistemic_status="SOURCE_OBSERVATION",
            body="A proposed observation.",
            rationale="Test the evidence boundary.",
        )


def test_unsupported_entry_types_are_rejected_before_writing(monkeypatch):
    def unexpected_write(**kwargs):
        pytest.fail("Writer must not be called for an unsupported entry.")

    monkeypatch.setattr(
        research_memory.quest_workbench_writer,
        "append_workbench",
        unexpected_write,
    )

    with pytest.raises(ValueError, match="only THINKING or LEARNING"):
        research_memory.record_research_memory(
            quest_id="QUEST-JOANE-GREENE-LIFE-001",
            entry_type="FINDING",
            epistemic_status="AI_PROPOSAL",
            body="A proposed finding.",
            rationale="Test the entry boundary.",
        )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("body", "", "body"),
        ("rationale", "  ", "rationale"),
    ],
)
def test_required_text_is_validated_before_writing(
    monkeypatch, field, value, message
):
    def unexpected_write(**kwargs):
        pytest.fail("Writer must not be called for invalid text.")

    monkeypatch.setattr(
        research_memory.quest_workbench_writer,
        "append_workbench",
        unexpected_write,
    )

    arguments = {
        "quest_id": "QUEST-JOANE-GREENE-LIFE-001",
        "entry_type": "THINKING",
        "epistemic_status": "AI_PROPOSAL",
        "body": "A research decision.",
        "rationale": "A reason for recording it.",
    }
    arguments[field] = value

    with pytest.raises(ValueError, match=message):
        research_memory.record_research_memory(**arguments)


def test_research_memory_records_learning_with_real_writer(quest):
    root, ledger = quest
    target = root / "learning.md"
    original = "# Existing learning\n"
    target.write_text(original, encoding="utf-8")

    result = research_memory.record_research_memory(
        quest_id=QUEST_ID,
        entry_type="LEARNING",
        epistemic_status="UNRESOLVED",
        body="An inaccessible catalogue does not establish that a record is absent.",
        rationale="Preserve the distinction between access failure and a completed search.",
        source_references=["TEST-ROUTE-001"],
        ledger=ledger,
    )

    content = target.read_text(encoding="utf-8")
    assert content.startswith(original)
    assert "inaccessible catalogue" in content
    assert "UNRESOLVED" in content
    assert "TEST-ROUTE-001" in content

    snapshot = root / result["snapshot"]
    assert snapshot.read_text(encoding="utf-8") == original

    history = load_history(ledger, QUEST_ID)
    assert len(history) == 2

    event = history[-1]
    assert event["event_id"] == result["event_id"]
    assert event["event_type"] == "QUEST_WORKBENCH_ENTRY_APPENDED"
    assert event["parent_event_id"] == "QEV-000001"
    assert event["details"]["evidence_promotion"] is False
    assert event["details"]["public_material_changed"] is False
