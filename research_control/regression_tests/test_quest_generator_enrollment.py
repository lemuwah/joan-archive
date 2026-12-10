from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "multi_agent_daily"))
sys.path.insert(0, str(ROOT / "tools" / "research_control"))
sys.path.insert(0, str(ROOT / "research_control" / "tools"))

import orchestrate  # noqa: E402
from quest_events import load_history  # noqa: E402


QUEST_ID = "QUEST-TEST-GENERATOR-ENROLLMENT"


def make_quest_ledger(path: Path) -> Path:
    root_event = {
        "event_id": "QEV-000001",
        "quest_id": QUEST_ID,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-08",
        "actor": "test",
        "description": "Temporary generator integration test Quest.",
    }
    path.write_text(json.dumps(root_event) + "\n", encoding="utf-8")
    return path


def make_inputs(tmp_path: Path):
    target_file = tmp_path / "targets.yml"
    target_file.write_text(
        yaml.safe_dump({"targets": []}),
        encoding="utf-8",
    )
    event_file = tmp_path / "research_events.jsonl"

    leads = [{
        "person_name": "Test person (unverified)",
        "lens": "test discovery lens",
        "query": "test source query",
        "result": {
            "title": "Synthetic source record",
            "record_id": "TEST-RECORD-001",
            "url": "https://example.invalid/test-record",
        },
    }]

    return target_file, event_file, leads


def read_events(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_generator_enrolls_target_only_in_explicit_quest(
    tmp_path, monkeypatch
):
    target_file, event_file, leads = make_inputs(tmp_path)
    quest_ledger = make_quest_ledger(tmp_path / "quest_events.jsonl")

    monkeypatch.setattr(
        orchestrate,
        "default_ledger",
        lambda quest_id: quest_ledger,
    )

    result = orchestrate.generate_search_targets(
        leads=leads,
        origin_event="EVT-test-origin",
        laws=["No Trust Without Evidence"],
        target_file=target_file,
        event_file=event_file,
        quest_id=QUEST_ID,
    )

    assert len(result["generated"]) == 1
    target = result["generated"][0]
    assert target["status"] == "READY_SHADOW"

    events = read_events(event_file)
    creation_events = [
        event for event in events
        if event.get("action") == "NEW_SEARCH_TARGET"
        and event.get("target") == target["target_id"]
    ]
    assert len(creation_events) == 1
    creation_event = creation_events[0]

    history = load_history(quest_ledger, QUEST_ID)
    enrollments = [
        event for event in history
        if event.get("event_type") == "TARGET_ENROLLED"
    ]
    assert len(enrollments) == 1

    enrollment = enrollments[0]
    assert enrollment["details"]["membership_kind"] == "DIRECT"
    assert enrollment["details"]["target_id"] == target["target_id"]
    assert (
        enrollment["details"]["target_creation_event_id"]
        == creation_event["event_id"]
    )
    assert enrollment["parent_event_id"] == "QEV-000001"

    provenance = result["generated_provenance"][0]
    assert provenance["target_id"] == target["target_id"]
    assert provenance["quest_enrollment_event_id"] == enrollment["event_id"]


def test_generator_without_quest_id_does_not_enroll_or_lookup_quest(
    tmp_path, monkeypatch
):
    target_file, event_file, leads = make_inputs(tmp_path)

    def unexpected_quest_lookup(_quest_id):
        raise AssertionError("Quest lookup occurred without an explicit Quest ID")

    monkeypatch.setattr(
        orchestrate,
        "default_ledger",
        unexpected_quest_lookup,
    )

    result = orchestrate.generate_search_targets(
        leads=leads,
        origin_event="EVT-test-origin",
        laws=["No Trust Without Evidence"],
        target_file=target_file,
        event_file=event_file,
    )

    assert len(result["generated"]) == 1
    target = result["generated"][0]
    assert target["status"] == "READY_SHADOW"

    assert len(result["generated_provenance"]) == 1
    assert (
        "quest_enrollment_event_id"
        not in result["generated_provenance"][0]
    )

    events = read_events(event_file)
    assert any(
        event.get("action") == "NEW_SEARCH_TARGET"
        and event.get("target") == target["target_id"]
        for event in events
    )
    assert not any(
        event.get("action") == "TARGET_ENROLLED"
        for event in events
    )


def test_generator_rejects_missing_quest_before_creating_targets(
    tmp_path, monkeypatch
):
    target_file, event_file, leads = make_inputs(tmp_path)
    original_targets = target_file.read_bytes()
    missing_ledger = tmp_path / "missing_quest_events.jsonl"

    monkeypatch.setattr(
        orchestrate,
        "default_ledger",
        lambda quest_id: missing_ledger,
    )

    with pytest.raises(ValueError, match="Quest ledger does not exist"):
        orchestrate.generate_search_targets(
            leads=leads,
            origin_event="EVT-test-origin",
            laws=["No Trust Without Evidence"],
            target_file=target_file,
            event_file=event_file,
            quest_id=QUEST_ID,
        )

    assert target_file.read_bytes() == original_targets
    assert not event_file.exists()
