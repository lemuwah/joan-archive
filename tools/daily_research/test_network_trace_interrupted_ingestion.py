"""Synthetic recovery test for interrupted network discovery ingestion."""

import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAILY_DIR = ROOT / "tools" / "daily_research"
CONTROL_DIR = ROOT / "tools" / "research_control"

for directory in (DAILY_DIR, CONTROL_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import ingest_discovery_runs as ingest
import run_network_trace as runner


def read_jsonl(path):
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_interrupted_network_trace_can_be_ingested_and_replayed(
    tmp_path, monkeypatch
):
    output_dir = tmp_path / "network-runs"
    ledger_file = tmp_path / "discovery-ledger.jsonl"
    target_file = tmp_path / "SEARCH_TARGETS.yml"
    event_file = tmp_path / "events.jsonl"

    calls = []

    def synthetic_search(session, query, rows):
        calls.append(query)

        if len(calls) == 1:
            return [{
                "source": "internet_archive",
                "record_id": "synthetic-interruption-record",
                "url": (
                    "https://example.org/"
                    "synthetic-interruption-record"
                ),
                "title": "Synthetic interrupted-run result",
                "creator": None,
                "date": None,
                "description": "Synthetic fixture; not historical evidence.",
            }]

        raise KeyboardInterrupt("synthetic interruption after first query")

    monkeypatch.setitem(
        runner.SEARCHERS,
        "internet_archive",
        synthetic_search,
    )
    monkeypatch.setattr(runner.time, "sleep", lambda _: None)

    args = Namespace(
        output=str(output_dir),
        max_queries=2,
        rows=3,
        delay=0,
        sources=["internet_archive"],
        dry_run=False,
        families=None,
    )

    # The second query interrupts execution after the first record was flushed.
    with pytest.raises(KeyboardInterrupt, match="synthetic interruption"):
        runner.run(args)

    result_files = list(output_dir.glob("network-trace-*.jsonl"))
    summary_files = list(output_dir.glob("*.summary.json"))

    assert len(calls) == 2
    assert len(result_files) == 1
    assert summary_files == []

    partial_file = result_files[0]
    partial_records = ingest._load_discovery_jsonl([partial_file])

    assert len(partial_records) == 1
    assert partial_records[0]["status"] == "FOUND"
    assert partial_records[0]["evidence_status"] == "NOT_VERIFIED"
    assert len(partial_records[0]["results"]) == 1

    destinations = {
        "ledger_file": ledger_file,
        "target_file": target_file,
        "event_file": event_file,
    }

    # First ingestion recovers the completed discovery record.
    ingest.ingest_records(partial_records, **destinations)

    observation_rows = read_jsonl(ledger_file)
    observations = [
        row for row in observation_rows
        if row.get("row_type") == "observation"
    ]
    links = [
        row for row in observation_rows
        if row.get("row_type") == "target_link"
    ]

    assert len(observations) == 1
    assert len(links) == 1
    assert links[0]["target_status"] == "READY_SHADOW"
    assert links[0]["identity_verified"] is False
    assert links[0]["evidence_promotion_performed"] is False

    import yaml

    targets = (
        yaml.safe_load(target_file.read_text(encoding="utf-8")) or {}
    ).get("targets", [])

    assert len(targets) == 1
    assert targets[0]["status"] == "READY_SHADOW"

    # Capture every destination after successful recovery.
    before_replay = {
        path: path.read_bytes() if path.exists() else None
        for path in destinations.values()
    }

    # Re-ingesting the exact same partial run must be idempotent.
    ingest.ingest_records(partial_records, **destinations)

    after_replay = {
        path: path.read_bytes() if path.exists() else None
        for path in destinations.values()
    }

    assert after_replay == before_replay
    assert len(read_jsonl(ledger_file)) == 2
    assert len(read_jsonl(event_file)) == 1


def test_malformed_discovery_input_causes_no_ingestion_writes(tmp_path):
    input_file = tmp_path / "malformed-discovery.jsonl"
    ledger_file = tmp_path / "discovery-ledger.jsonl"
    target_file = tmp_path / "SEARCH_TARGETS.yml"
    event_file = tmp_path / "events.jsonl"

    input_file.write_text(
        '{"synthetic": "valid prefix"}\n'
        '{"broken": not-valid-json}\n',
        encoding="utf-8",
    )

    # Seed destinations so the test detects modification as well as creation.
    ledger_file.write_bytes(b'{"sentinel":"ledger"}\n')
    target_file.write_bytes(b"sentinel: targets\n")
    event_file.write_bytes(b'{"sentinel":"events"}\n')

    destinations = (ledger_file, target_file, event_file)
    before = tuple(path.read_bytes() for path in destinations)

    with pytest.raises(ValueError, match="Invalid JSONL.*line 2"):
        ingest.main([
            str(input_file),
            "--ledger", str(ledger_file),
            "--targets", str(target_file),
            "--events", str(event_file),
            "--apply",
        ])

    after = tuple(path.read_bytes() for path in destinations)

    assert after == before


def test_retry_recovers_after_event_append_before_target_publication(
    tmp_path, monkeypatch
):
    ledger_file = tmp_path / "discovery-ledger.jsonl"
    target_file = tmp_path / "SEARCH_TARGETS.yml"
    event_file = tmp_path / "events.jsonl"

    item = {
        "planner": "network_trace",
        "run_id": "synthetic-event-boundary-run",
        "plan_id": "synthetic-event-boundary-plan",
        "family": "synthetic",
        "query": "synthetic recovery boundary",
        "status": "FOUND",
        "results": [{
            "source": "internet_archive",
            "record_id": "synthetic-event-boundary-record",
            "url": "https://example.org/synthetic-event-boundary",
            "title": "Synthetic recovery boundary",
        }],
        "human_review_required": True,
        "evidence_status": "NOT_VERIFIED",
    }

    original_write_text = Path.write_text
    failed_once = {"value": False}

    def fail_target_publication(path, data, *args, **kwargs):
        if path == target_file and not failed_once["value"]:
            failed_once["value"] = True
            raise OSError("synthetic failure after event append")
        return original_write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_target_publication)

    destinations = {
        "ledger_file": ledger_file,
        "target_file": target_file,
        "event_file": event_file,
    }

    with pytest.raises(OSError, match="after event append"):
        ingest.ingest_records([item], **destinations)

    # The observation and event survived; target and link did not.
    assert len(read_jsonl(ledger_file)) == 1
    assert len(read_jsonl(event_file)) == 1
    assert not target_file.exists()
    assert not [
        row for row in read_jsonl(ledger_file)
        if row.get("row_type") == "target_link"
    ]

    # Retry must reuse the existing event and finish publication.
    ingest.ingest_records([item], **destinations)

    observations = [
        row for row in read_jsonl(ledger_file)
        if row.get("row_type") == "observation"
    ]
    links = [
        row for row in read_jsonl(ledger_file)
        if row.get("row_type") == "target_link"
    ]
    targets = (
        __import__("yaml").safe_load(
            target_file.read_text(encoding="utf-8")
        ) or {}
    ).get("targets", [])

    assert len(observations) == 1
    assert len(links) == 1
    assert len(targets) == 1
    assert len(read_jsonl(event_file)) == 1
    assert targets[0]["status"] == "READY_SHADOW"
    assert links[0]["target_id"] == targets[0]["target_id"]
    assert links[0]["identity_verified"] is False
    assert links[0]["evidence_promotion_performed"] is False
