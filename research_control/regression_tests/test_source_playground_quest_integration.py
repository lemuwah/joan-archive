from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

PLAYGROUND = ROOT / "agents/Public_Steward/source_playground.md"
README = ROOT / "agents/Public_Steward/README.md"
CONSTITUTION = ROOT / "agents/Public_Steward/CONSTITUTION.md"
QUEST = (
    ROOT
    / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/QUEST.md"
)
WORKBENCH = (
    ROOT
    / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001/"
    "legal_transactional_climate.md"
)


def test_connected_research_documents_exist():
    for path in (PLAYGROUND, README, QUEST, WORKBENCH):
        assert path.is_file(), path


def test_source_playground_uses_current_quest_purpose():
    text = PLAYGROUND.read_text(encoding="utf-8")

    assert "The Joane Greene Life and Ancestral Context Quest" in text
    assert "Do not presume Joane's maiden name, birthplace, parentage" in text
    assert "A research path is not proof of identity" in text
    assert "Who was Joane Greene really?" not in text


def test_source_playground_hands_discoveries_to_context_workbench():
    text = PLAYGROUND.read_text(encoding="utf-8")

    assert "Connection to the Quest's historical-context workbench" in text
    assert "legal_transactional_climate.md" in text
    assert "The research handoff" in text
    assert "Revisit is part of the source lifecycle" in text
    assert "A source processed for one question is not necessarily exhausted." in text


def test_stewie_readme_defines_discovery_context_revisit_sequence():
    text = README.read_text(encoding="utf-8")

    assert "Quest research handoff" in text
    assert "Operating sequence" in text
    assert "source_playground.md" in text
    assert "legal_transactional_climate.md" in text
    assert "Return to the source when new questions or evidence justify it." in text
    assert "Do not create a duplicate source registry" in text


def test_quest_instructions_connect_workbenches_without_evidence_promotion():
    text = QUEST.read_text(encoding="utf-8")

    assert "Connected research workbenches" in text
    assert "agents/Public_Steward/source_playground.md" in text
    assert "legal_transactional_climate.md" in text
    assert "does not automatically enroll a source or promote evidence" in text
    assert " ".join(text.split()).find(
        "Do not create a duplicate source registry or ledger"
    ) >= 0


def test_context_workbench_remains_distinct_from_evidence():
    text = WORKBENCH.read_text(encoding="utf-8")

    assert "Context does not become evidence about Joane" in text
    assert "No contextual interpretation may silently change an Evidence Event" in text
    assert "Processed does not mean exhausted." in text


def test_open_trail_principle_preserves_question_specific_relevance():
    documents = (PLAYGROUND, CONSTITUTION, README, QUEST)

    for path in documents:
        text = path.read_text(encoding="utf-8")
        assert "Open Trail Principle" in text
        assert "irrelevant to one question" in text or (
            "irrelevant to one question" in " ".join(text.split())
        )
        assert "identity" in text.lower()
        assert "original discovery" in text.lower()

    playground = PLAYGROUND.read_text(encoding="utf-8")
    constitution = CONSTITUTION.read_text(encoding="utf-8")

    assert "does not create an evidence status" in playground
    assert "does not create an evidence status" in constitution
    assert "does not" in playground
    assert "Found Artifact" in playground
