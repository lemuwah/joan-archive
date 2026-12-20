from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "research_control"
CONTROL_TOOLS = ROOT / "research_control" / "tools"

sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(CONTROL_TOOLS))

import execute_search_targets as executor
import record_found_artifacts as artifacts
import record_search_arrivals as arrivals


LIVE_FILES = [
    ROOT / "research_queue" / "SEARCH_TARGETS.yml",
    ROOT / "research_queue" / "research_events.jsonl",
    ROOT / "research_control" / "search_events.jsonl",
    ROOT / "research_control" / "found_artifacts.jsonl",
    ROOT / "research_control" / "evidence_events.jsonl",
    ROOT / "research_queue" / "quests" /
        "QUEST-JOANE-GREENE-LIFE-001" / "events.jsonl",
]


def snapshot(paths: list[Path]) -> dict[str, bytes | None]:
    return {
        str(path): path.read_bytes() if path.exists() else None
        for path in paths
    }


def test_executor_router_chain_is_isolated(tmp_path, monkeypatch):
    # Capture every relevant live file before the rehearsal.
    live_before = snapshot(LIVE_FILES)

    target_file = tmp_path / "targets.yml"
    result_dir = tmp_path / "results"
    event_ledger = tmp_path / "research_events.jsonl"
    arrival_ledger = tmp_path / "search_events.jsonl"
    artifact_ledger = tmp_path / "found_artifacts.jsonl"

    target = {
        "target_id": "ST-ISOLATED-EXECUTOR-001",
        "question": "Synthetic integration-test search",
        "person_slots": ["Synthetic Person"],
        "jurisdictions": ["Synthetic jurisdiction"],
        "record_families": ["land"],
        "date_range": {"start": 1600, "end": 1800},
        "name_variants": ["Synthetic Person"],
        "laws": [],
        "disproof_record": "",
        "rows": 5,
        "status": "READY",
        "target_type": "DOCUMENT",
        "origin_event": "",
    }

    target_file.write_text(
        yaml.safe_dump({"targets": [target]}, sort_keys=False),
        encoding="utf-8",
    )

    # Mock only the external search calls.
    def fake_ia(session, query, rows):
        return [{
            "url": "https://example.org/synthetic-record-001",
            "record_id": "SYNTHETIC-REC-001",
            "title": "Synthetic integration-test record",
            "description": "Synthetic data only. Not a historical source.",
            "date": "1680",
            "collection": "Synthetic test collection",
        }]

    def fake_loc(session, query, rows):
        return []

    monkeypatch.setattr(executor, "ia_search", fake_ia)
    monkeypatch.setattr(executor, "loc_search", fake_loc)

    # Redirect all executor and ledger writes to this test's temp directory.
    monkeypatch.setattr(executor, "TARGET_FILE", target_file)
    monkeypatch.setattr(executor, "RESULT_DIR", result_dir)
    monkeypatch.setattr(executor, "EVENT_FILE", event_ledger)
    monkeypatch.setattr(arrivals, "SEARCH_LEDGER", arrival_ledger)
    monkeypatch.setattr(artifacts, "ARTIFACT_LEDGER", artifact_ledger)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "execute_search_targets.py",
            "--target", target["target_id"],
            "--targets-file", str(target_file),
            "--rows", "5",
            "--delay", "0",
        ],
    )

    # Real executor, Event Spine, router, target writer, and ledger writers.
    executor.main()

    # 1. The original target was executed only in the temporary registry.
    updated_targets = yaml.safe_load(
        target_file.read_text(encoding="utf-8")
    )["targets"]

    original = next(
        item for item in updated_targets
        if item["target_id"] == target["target_id"]
    )
    assert original["status"] == "EXECUTED"

    # 2. Exactly one child target was generated, and remains shadow-only.
    children = [
        item for item in updated_targets
        if item["target_id"] != target["target_id"]
    ]
    assert len(children) == 1
    assert children[0]["status"] == "READY_SHADOW"

    # 3. One finalized executor artifact exists and records the real event ID.
    result_files = list(result_dir.glob("*.json"))
    assert len(result_files) == 1

    result = json.loads(result_files[0].read_text(encoding="utf-8"))
    assert result["result_status"] == "FOUND"
    assert result["event_id"]

    # 4. The real Event Spine contains execution, child creation, and routing.
    events = [
        json.loads(line)
        for line in event_ledger.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    actions = [event["action"] for event in events]

    assert actions.count("SEARCH_TARGET_EXECUTED") == 1
    assert actions.count("NEW_SEARCH_TARGET") == 1
    assert actions.count("SEARCH_RESULT_ROUTED") == 1

    routed = next(
        event for event in events
        if event["action"] == "SEARCH_RESULT_ROUTED"
    )
    assert routed["target"] == children[0]["target_id"]
    assert routed["status"] == "READY_SHADOW"

    # 5. Both source-specific arrivals were preserved.
    persisted_arrivals = [
        json.loads(line)
        for line in arrival_ledger.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    outcomes = {
        item["source"]["name"]: item["result"]["outcome"]
        for item in persisted_arrivals
    }
    assert outcomes["internet_archive"] == "RESULT_LOCATED"
    assert outcomes["library_of_congress"] == "NO_RESULT_LOCATED"

    # 6. The synthetic discovery produced one source-specific Found Artifact.
    persisted_artifacts = [
        json.loads(line)
        for line in artifact_ledger.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(persisted_artifacts) == 1
    assert persisted_artifacts[0]["search_ref"]["target_id"] == target["target_id"]

    # 7. Every protected live file remains byte-for-byte unchanged.
    live_after = snapshot(LIVE_FILES)
    assert live_after == live_before, (
        "The isolated rehearsal changed one or more live archive files."
    )


def test_ready_shadow_target_cannot_execute_or_write_outputs(
    tmp_path, monkeypatch
):
    live_before = snapshot(LIVE_FILES)

    target_file = tmp_path / "targets.yml"
    result_dir = tmp_path / "results"
    event_ledger = tmp_path / "research_events.jsonl"
    arrival_ledger = tmp_path / "search_events.jsonl"
    artifact_ledger = tmp_path / "found_artifacts.jsonl"

    target = {
        "target_id": "ST-SHADOW-REFUSAL-001",
        "question": "Synthetic refusal test; no historical evidence.",
        "person_slots": ["Synthetic Person"],
        "jurisdictions": ["Synthetic jurisdiction"],
        "record_families": ["land"],
        "date_range": {"start": 1600, "end": 1800},
        "name_variants": ["Synthetic Person"],
        "laws": [],
        "disproof_record": "",
        "rows": 5,
        "status": "READY_SHADOW",
        "target_type": "DOCUMENT",
        "origin_event": "",
    }

    target_file.write_text(
        yaml.safe_dump({"targets": [target]}, sort_keys=False),
        encoding="utf-8",
    )
    original_target_bytes = target_file.read_bytes()

    search_calls = []

    def unexpected_search(*args, **kwargs):
        search_calls.append((args, kwargs))
        return []

    monkeypatch.setattr(executor, "ia_search", unexpected_search)
    monkeypatch.setattr(executor, "loc_search", unexpected_search)

    monkeypatch.setattr(executor, "TARGET_FILE", target_file)
    monkeypatch.setattr(executor, "RESULT_DIR", result_dir)
    monkeypatch.setattr(executor, "EVENT_FILE", event_ledger)
    monkeypatch.setattr(arrivals, "SEARCH_LEDGER", arrival_ledger)
    monkeypatch.setattr(artifacts, "ARTIFACT_LEDGER", artifact_ledger)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "execute_search_targets.py",
            "--target", target["target_id"],
            "--targets-file", str(target_file),
            "--rows", "5",
            "--delay", "0",
        ],
    )

    with pytest.raises(
        SystemExit,
        match=r"TARGET_NOT_EXECUTABLE: .*status=READY_SHADOW",
    ):
        executor.main()

    assert search_calls == []
    assert target_file.read_bytes() == original_target_bytes
    assert not result_dir.exists()
    assert not event_ledger.exists()
    assert not arrival_ledger.exists()
    assert not artifact_ledger.exists()
    assert snapshot(LIVE_FILES) == live_before
