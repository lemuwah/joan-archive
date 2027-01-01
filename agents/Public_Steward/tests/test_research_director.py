
import json
from pathlib import Path

import pytest

from agents.Public_Steward.research_director import execute_research_route
from agents.Public_Steward.research_engine import (
    ResearchRoute,
    RepositoryResponse,
)


QUEST_ID = "QUEST-TEST-DIRECTOR-001"


class RecordingAdapter:
    name = "TEST_REPOSITORY"

    def __init__(self):
        self.calls = []

    def search(self, route):
        self.calls.append(route)
        return RepositoryResponse(
            records=[{"record_id": "TEST-RECORD-001"}],
            complete=True,
        )


def make_event(event_id, event_type, lineage_role, parent_event_id):
    return {
        "event_id": event_id,
        "quest_id": QUEST_ID,
        "event_type": event_type,
        "lineage_role": lineage_role,
        "parent_event_id": parent_event_id,
        "recorded_on": "2026-01-01",
        "actor": "Director test",
        "description": "Synthetic test event.",
    }


def make_ledger(tmp_path, quest_id=QUEST_ID, event_count=2):
    root = tmp_path / "repository"
    quest_dir = root / "research_queue" / "quests" / quest_id
    quest_dir.mkdir(parents=True)
    ledger = quest_dir / "events.jsonl"

    events = [
        make_event("QEV-000001", "QUEST_OPENED", "ROOT_EVENT", None)
    ]

    if event_count >= 2:
        events.append(
            make_event(
                "QEV-000002",
                "RESEARCH_CYCLE_STARTED",
                "QUEST_EVENT",
                "QEV-000001",
            )
        )

    ledger.write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    return root, ledger


def make_route(parent_event_id=None):
    return ResearchRoute(
        research_question="What records survive in this test repository?",
        repository="TEST_REPOSITORY",
        query="synthetic test query",
        access_method="test adapter",
        rationale="Verify director orchestration and event recording.",
        parent_event_id=parent_event_id,
    )


def read_events(ledger):
    return [
        json.loads(line)
        for line in ledger.read_text(encoding="utf-8").splitlines()
    ]


def test_successful_route_appends_outcome_to_latest_quest_event(tmp_path):
    root, ledger = make_ledger(tmp_path)
    adapter = RecordingAdapter()

    result = execute_research_route(
        make_route(),
        {"TEST_REPOSITORY": adapter},
        QUEST_ID,
        ledger,
        root=root,
    )

    events = read_events(ledger)
    recorded = events[-1]

    assert len(adapter.calls) == 1
    assert result["status"] == "RESULTS_FOUND"
    assert result["attempted"] is True
    assert result["evidence_status"] == "NOT_EVIDENCE"
    assert result["parent_event_id"] == "QEV-000002"
    assert recorded["event_id"] == "QEV-000003"
    assert recorded["event_type"] == "RESEARCH_ROUTE_OUTCOME_RECORDED"
    assert recorded["parent_event_id"] == "QEV-000002"
    assert recorded["details"]["evidence_promotion"] is False
    assert recorded["details"]["historical_conclusion_changed"] is False
    assert len(events) == 3


def test_explicit_existing_parent_is_preserved(tmp_path):
    root, ledger = make_ledger(tmp_path)
    adapter = RecordingAdapter()

    result = execute_research_route(
        make_route(parent_event_id="QEV-000001"),
        {"TEST_REPOSITORY": adapter},
        QUEST_ID,
        ledger,
        root=root,
    )

    assert result["parent_event_id"] == "QEV-000001"
    assert read_events(ledger)[-1]["parent_event_id"] == "QEV-000001"


def test_rejects_ledger_for_another_quest(tmp_path):
    root, ledger = make_ledger(tmp_path)
    other_dir = root / "research_queue" / "quests" / "QUEST-OTHER-001"
    other_dir.mkdir(parents=True)
    other_ledger = other_dir / "events.jsonl"
    other_ledger.write_text("{}\n", encoding="utf-8")

    adapter = RecordingAdapter()

    with pytest.raises(ValueError, match="specified Quest"):
        execute_research_route(
            make_route(),
            {"TEST_REPOSITORY": adapter},
            QUEST_ID,
            other_ledger,
            root=root,
        )

    assert adapter.calls == []


def test_rejects_ledger_outside_approved_root(tmp_path):
    root, _ = make_ledger(tmp_path)
    outside = tmp_path / "outside" / "events.jsonl"
    outside.parent.mkdir()
    outside.write_text("{}\n", encoding="utf-8")

    adapter = RecordingAdapter()

    with pytest.raises(ValueError, match="specified Quest"):
        execute_research_route(
            make_route(),
            {"TEST_REPOSITORY": adapter},
            QUEST_ID,
            outside,
            root=root,
        )

    assert adapter.calls == []


def test_rejects_unknown_parent_before_adapter_execution(tmp_path):
    root, ledger = make_ledger(tmp_path)
    adapter = RecordingAdapter()
    original = ledger.read_bytes()

    with pytest.raises(ValueError, match="parent event does not exist"):
        execute_research_route(
            make_route(parent_event_id="QEV-999999"),
            {"TEST_REPOSITORY": adapter},
            QUEST_ID,
            ledger,
            root=root,
        )

    assert adapter.calls == []
    assert ledger.read_bytes() == original


def test_missing_adapter_is_recorded_as_not_attempted(tmp_path):
    root, ledger = make_ledger(tmp_path)

    result = execute_research_route(
        make_route(),
        {},
        QUEST_ID,
        ledger,
        root=root,
    )

    recorded = read_events(ledger)[-1]

    assert result["status"] == "NOT_ATTEMPTED"
    assert result["attempted"] is False
    assert result["evidence_status"] == "NOT_EVIDENCE"
    assert recorded["event_type"] == "RESEARCH_ROUTE_OUTCOME_RECORDED"
    assert recorded["details"]["attempted"] is False
    assert recorded["details"]["evidence_promotion"] is False


def test_rejects_symlinked_quest_directory_when_supported(tmp_path):
    root, _ = make_ledger(tmp_path, event_count=1)
    quest_parent = root / "research_queue" / "quests"
    quest_dir = quest_parent / QUEST_ID
    external_dir = tmp_path / "external-quest"
    external_dir.mkdir()
    (external_dir / "events.jsonl").write_text(
        json.dumps(
            make_event("QEV-000001", "QUEST_OPENED", "ROOT_EVENT", None)
        ) + "\n",
        encoding="utf-8",
    )

    (quest_dir / 'events.jsonl').unlink()
    quest_dir.rmdir()

    try:
        quest_dir.symlink_to(external_dir, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Directory symlinks unavailable: {exc}")

    adapter = RecordingAdapter()

    with pytest.raises(ValueError, match="Symlinks"):
        execute_research_route(
            make_route(),
            {"TEST_REPOSITORY": adapter},
            QUEST_ID,
            quest_dir / "events.jsonl",
            root=root,
        )

    assert adapter.calls == []


def test_rejects_symlinked_repository_root_when_supported(tmp_path):
    real_root, ledger = make_ledger(tmp_path)
    linked_root = tmp_path / "repository-link"

    try:
        linked_root.symlink_to(real_root, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Directory symlinks unavailable: {exc}")

    linked_ledger = (
        linked_root / "research_queue" / "quests" / QUEST_ID / "events.jsonl"
    )
    adapter = RecordingAdapter()

    with pytest.raises(ValueError, match="repository root"):
        execute_research_route(
            make_route(),
            {"TEST_REPOSITORY": adapter},
            QUEST_ID,
            linked_ledger,
            root=linked_root,
        )

    assert adapter.calls == []
