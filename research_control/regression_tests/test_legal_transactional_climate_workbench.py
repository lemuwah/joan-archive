from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKBENCH = (
    ROOT
    / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/"
    "legal_transactional_climate.md"
)


def test_legal_transactional_climate_workbench_exists():
    assert WORKBENCH.is_file()


def test_workbench_preserves_open_ended_learning():
    text = WORKBENCH.read_text(encoding="utf-8")

    assert "ACTIVE LEARNING" in text
    assert "This is an active workbench, not a finished reference page." in text
    assert "Processed does not mean exhausted." in text
    assert "New discoveries may add, reorder, split," in text


def test_workbench_separates_evidence_context_and_interpretation():
    text = WORKBENCH.read_text(encoding="utf-8")

    for category in (
        "DOCUMENTED",
        "CONTEXT",
        "INTERPRETATION",
        "HYPOTHESIS",
        "UNRESOLVED",
        "CONTRADICTED",
        "REVISIT",
    ):
        assert f"- {category}:" in text

    assert "Context does not become evidence about Joane" in text
    assert "No contextual interpretation may silently change an Evidence Event" in text


def test_workbench_preserves_historical_authority_questions():
    text = WORKBENCH.read_text(encoding="utf-8")

    for phrase in (
        "Indigenous, colonial, local, corporate, familial",
        "recognized, disputed, exercised, or ignored",
        "Consent, capacity, coercion",
        "Potential exposure is not proof",
        "Do not treat colonial records as complete descriptions",
    ):
        assert phrase in text


def test_legacy_framework_is_a_lead_not_automatically_verified():
    text = WORKBENCH.read_text(encoding="utf-8")

    assert "research/legal_danger_framework.md" in text
    assert "It is not adopted wholesale as verified history." in text
    assert "Initial topics for investigation" in text


def test_workbench_milestone_can_be_recorded_in_synthetic_quest_history(tmp_path):
    import json
    import sys

    sys.path.insert(0, str(ROOT))
    from tools.research_control import quest_events as qe

    quest_id = "QUEST-JOANE-GREENE-LIFE-001"
    ledger = tmp_path / "events.jsonl"

    root = {
        "event_id": "QEV-000001",
        "quest_id": quest_id,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-10",
        "actor": "test",
        "description": "Synthetic Quest root.",
    }
    ledger.write_text(json.dumps(root) + "\n", encoding="utf-8")
    original_production_history = (
        ROOT / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/events.jsonl"
    ).read_bytes()

    fields = {
        "quest_id": quest_id,
        "event_type": "LEGAL_TRANSACTIONAL_CLIMATE_WORKBENCH_CREATED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": "QEV-000001",
        "recorded_on": "2026-12-10",
        "actor": "Public Steward (Stewie)",
        "description": (
            "Created the living Legal & Transactional Climate research "
            "workbench. This records a research-process milestone, not "
            "historical evidence or a verified conclusion."
        ),
        "anchor_references": [
            "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/"
            "legal_transactional_climate.md"
        ],
        "limitations": [
            "Workbench topics are research questions, not established facts.",
            "No historical claim was verified or promoted by this event.",
        ],
        "details": {
            "workbench_path": (
                "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/"
                "legal_transactional_climate.md"
            ),
            "purpose": "Ongoing historical and transactional context research.",
            "evidence_status_effect": "NONE",
        },
    }

    generated_id = qe.append_event_with_generated_id(
        fields, quest_id, ledger
    )

    history = qe.load_history(ledger, quest_id)
    event = history[-1]

    assert generated_id == "QEV-000002"
    assert event["event_type"] == "LEGAL_TRANSACTIONAL_CLIMATE_WORKBENCH_CREATED"
    assert event["parent_event_id"] == "QEV-000001"
    assert event["lineage_role"] == "QUEST_EVENT"
    assert event["details"]["evidence_status_effect"] == "NONE"
    assert "not historical evidence" in event["description"]
    assert original_production_history == (
        ROOT / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/events.jsonl"
    ).read_bytes()
