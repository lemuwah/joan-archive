import hashlib
import json
from pathlib import Path

import pytest

from agents.Public_Steward.coordinator import (
    ROOT,
    GOVERNING_FILES,
    REFERENCE_FILES,
    build_context,
    discover_quest_files,
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_coordinator_reads_current_quest_without_changing_files():
    quest_dir = (
        ROOT
        / "research_queue"
        / "quests"
        / "QUEST-JOANE-GREENE-LIFE-001"
    )
    ledger = quest_dir / "events.jsonl"

    files = [
        ROOT / "theory/three_laws.md",
        ROOT / "AGENT_GUARDRAILS.md",
        ROOT / "agents/Public_Steward/CONSTITUTION.md",
        quest_dir / "whiteboard.md",
        ledger,
    ]
    before = {path: sha256(path) for path in files}

    context = build_context()

    after = {path: sha256(path) for path in files}

    assert before == after
    assert context["mode"] == "READ_ONLY"
    assert context["event_history"]["event_count"] == 4
    assert context["event_history"]["latest_event_id"] == "QEV-000004"

    event_history = context["event_history"]
    assert event_history["ledger_sha256"] == sha256(ledger)
    assert len(event_history["history_sha256"]) == 64
    assert all(
        character in "0123456789abcdef"
        for character in event_history["history_sha256"]
    )
    assert context["permissions"]["write_quest_documents"] is False
    assert context["permissions"]["enroll_targets"] is False
    assert context["permissions"]["promote_evidence"] is False
    assert context["permissions"]["external_actions"] is False


def test_coordinator_refuses_missing_quest_workspace(tmp_path):
    with pytest.raises(FileNotFoundError, match="Quest workspace missing"):
        build_context(root=tmp_path, quest_id="QUEST-DOES-NOT-EXIST")


def test_governing_documents_have_sha256_fingerprints():
    context = build_context()

    for document in context["governing_documents"]:
        assert len(document["sha256"]) == 64
        assert all(c in "0123456789abcdef" for c in document["sha256"])


def test_discover_quest_files_excludes_backups(tmp_path):
    for name in (
        "QUEST.md",
        "whiteboard.md",
        "old.bak",
        "QUEST.md.pre-review.bak",
    ):
        (tmp_path / name).write_text("# Test\\n", encoding="utf-8")

    found = {path.name for path in discover_quest_files(tmp_path)}

    assert found == {"QUEST.md", "whiteboard.md"}


def test_context_loads_all_current_quest_markdown_without_changes():
    quest_dir = (
        ROOT
        / "research_queue"
        / "quests"
        / "QUEST-JOANE-GREENE-LIFE-001"
    )

    expected = sorted(
        path.name for path in quest_dir.glob("*.md")
        if not path.name.endswith(".bak")
        and ".pre-" not in path.name
    )

    before = {
        path: sha256(path)
        for path in quest_dir.glob("*.md")
    }

    context = build_context()

    after = {
        path: sha256(path)
        for path in quest_dir.glob("*.md")
    }

    actual = sorted(
        Path(item["path"]).name
        for item in context["quest_documents"]
    )

    assert actual == expected
    assert before == after


def test_coordinator_supports_an_alternate_repository_root(tmp_path):
    quest_id = "QUEST-ALT-ROOT-001"
    quest_dir = tmp_path / "research_queue" / "quests" / quest_id
    quest_dir.mkdir(parents=True)

    for relative_path in (*GOVERNING_FILES, *REFERENCE_FILES):
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"# Synthetic test document: {relative_path}\n",
            encoding="utf-8",
        )

    (quest_dir / "QUEST.md").write_text(
        "# Synthetic Quest\n",
        encoding="utf-8",
    )

    root_event = {
        "event_id": "QEV-000001",
        "quest_id": quest_id,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-16",
        "actor": "test",
        "description": "Synthetic isolated Quest root.",
    }

    ledger = quest_dir / "events.jsonl"
    ledger.write_text(json.dumps(root_event) + "\n", encoding="utf-8")

    context = build_context(root=tmp_path, quest_id=quest_id)

    assert context["quest_id"] == quest_id
    assert context["event_history"]["event_count"] == 1
    assert context["event_history"]["latest_event_id"] == "QEV-000001"
    assert context["event_history"]["ledger_sha256"] == sha256(ledger)
    assert len(context["event_history"]["history_sha256"]) == 64

    for collection in (
        context["governing_documents"],
        context["reference_documents"],
        context["quest_documents"],
    ):
        for document in collection:
            assert not Path(document["path"]).is_absolute()

def test_coordinator_refuses_malformed_quest_ledger(tmp_path):
    quest_id = "QUEST-BROKEN-LEDGER-001"
    quest_dir = tmp_path / "research_queue" / "quests" / quest_id
    quest_dir.mkdir(parents=True)

    for relative_path in (*GOVERNING_FILES, *REFERENCE_FILES):
        document = tmp_path / relative_path
        document.parent.mkdir(parents=True, exist_ok=True)
        document.write_text(
            f"# Synthetic test document: {relative_path}\\n",
            encoding="utf-8",
        )

    (quest_dir / "QUEST.md").write_text(
        "# Synthetic Quest\\n",
        encoding="utf-8",
    )

    (quest_dir / "events.jsonl").write_text(
        '{"event_id": "QEV-000001", this is not valid JSON}\\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid JSON at ledger line 1"):
        build_context(root=tmp_path, quest_id=quest_id)

def test_coordinator_preserves_every_input_file(tmp_path):
    quest_id = "QUEST-READONLY-SNAPSHOT-001"
    quest_dir = tmp_path / "research_queue" / "quests" / quest_id
    quest_dir.mkdir(parents=True)

    input_files = []

    for relative_path in (*GOVERNING_FILES, *REFERENCE_FILES):
        document = tmp_path / relative_path
        document.parent.mkdir(parents=True, exist_ok=True)
        document.write_text(
            f"# Synthetic test document: {relative_path}\n",
            encoding="utf-8",
        )
        input_files.append(document)

    quest_document = quest_dir / "QUEST.md"
    quest_document.write_text("# Synthetic Quest\n", encoding="utf-8")
    input_files.append(quest_document)

    root_event = {
        "event_id": "QEV-000001",
        "quest_id": quest_id,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-16",
        "actor": "test",
        "description": "Synthetic isolated Quest root.",
    }

    ledger = quest_dir / "events.jsonl"
    ledger.write_text(json.dumps(root_event) + "\n", encoding="utf-8")
    input_files.append(ledger)

    before = {item: sha256(item) for item in input_files}

    context = build_context(root=tmp_path, quest_id=quest_id)

    after = {item: sha256(item) for item in input_files}

    assert before == after
    assert context["mode"] == "READ_ONLY"
    assert context["event_history"]["event_count"] == 1
    assert context["permissions"]["write_quest_documents"] is False
    assert context["permissions"]["modify_governing_documents"] is False

