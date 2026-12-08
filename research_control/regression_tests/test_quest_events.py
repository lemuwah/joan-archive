"""Regression tests for branch-aware Quest event history."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.research_control import quest_events as qe

QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


def root_event(quest_id=QUEST_ID):
    return {
        "event_id": "QEV-000001",
        "quest_id": quest_id,
        "event_type": "QUEST_OPENED",
        "lineage_role": "ROOT_EVENT",
        "parent_event_id": None,
        "recorded_on": "2026-12-06",
        "actor": "test",
        "description": "Synthetic test root.",
    }


def child_event(event_id, parent_id="QEV-000001", quest_id=QUEST_ID):
    return {
        "event_id": event_id,
        "quest_id": quest_id,
        "event_type": "RESEARCH_NOTE_RECORDED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_id,
        "recorded_on": "2026-12-06",
        "actor": "test",
        "description": "Synthetic test event.",
        "details": {"test_only": True},
    }


def write_ledger(path, *events):
    path.write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )


def test_next_event_id_follows_root_event():
    assert qe.next_event_id([root_event()]) == "QEV-000002"


def test_next_event_id_uses_highest_existing_sequence():
    history = [
        root_event(),
        child_event("QEV-000004"),
        child_event("QEV-000009"),
    ]

    assert qe.next_event_id(history) == "QEV-000010"


def test_next_event_id_rejects_empty_history():
    with pytest.raises(ValueError, match="empty"):
        qe.next_event_id([])


def test_next_event_id_rejects_malformed_existing_id():
    history = [root_event(), child_event("QEV-not-a-number")]

    with pytest.raises(ValueError, match="Invalid Quest event ID"):
        qe.next_event_id(history)


def test_next_event_id_does_not_modify_history():
    history = [root_event()]
    before = json.dumps(history, sort_keys=True)

    qe.next_event_id(history)

    assert json.dumps(history, sort_keys=True) == before


def test_existing_quest_root_replays_without_modification():
    ledger = ROOT / "research_queue/quests" / QUEST_ID / "events.jsonl"
    before = ledger.read_bytes()

    history = qe.load_history(ledger, QUEST_ID)

    assert len(history) == 1
    assert history[0]["event_id"] == "QEV-000001"
    assert history[0]["lineage_role"] == "ROOT_EVENT"
    assert ledger.read_bytes() == before


def test_valid_child_event_appends_to_temporary_ledger(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())

    event = child_event("QEV-000002")
    qe.append_event(event, QUEST_ID, ledger)

    history = qe.load_history(ledger, QUEST_ID)
    assert [item["event_id"] for item in history] == [
        "QEV-000001",
        "QEV-000002",
    ]


def test_parallel_branches_are_valid(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(
        ledger,
        root_event(),
        child_event("QEV-000002"),
        child_event("QEV-000003"),
    )

    history = qe.load_history(ledger, QUEST_ID)
    assert len(history) == 3
    assert history[1]["parent_event_id"] == "QEV-000001"
    assert history[2]["parent_event_id"] == "QEV-000001"


@pytest.mark.parametrize(
    "event, message",
    [
        (child_event("QEV-000002", parent_id=None), "must name its parent"),
        (child_event("QEV-000002", parent_id="QEV-000009"), "does not exist"),
        (
            child_event("QEV-000002", quest_id="QUEST-OTHER-001"),
            "does not match",
        ),
        (
            {
                **child_event("QEV-000002"),
                "lineage_role": "ROOT_EVENT",
            },
            "must use lineage_role",
        ),
        (
            child_event("QEV-000001"),
            "Duplicate event ID",
        ),
    ],
)
def test_invalid_candidate_is_rejected_without_modification(
    tmp_path, event, message
):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())
    before = ledger.read_bytes()

    with pytest.raises(ValueError, match=message):
        qe.append_event(event, QUEST_ID, ledger)

    assert ledger.read_bytes() == before


def test_malformed_history_is_rejected_without_modification(tmp_path):
    ledger = tmp_path / "events.jsonl"
    ledger.write_text('{"event_id": "broken"}\n', encoding="utf-8")
    before = ledger.read_bytes()

    with pytest.raises(ValueError):
        qe.append_event(child_event("QEV-000002"), QUEST_ID, ledger)

    assert ledger.read_bytes() == before


def test_forward_parent_reference_is_rejected(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(
        ledger,
        root_event(),
        child_event("QEV-000002", parent_id="QEV-000003"),
    )

    with pytest.raises(ValueError, match="missing or does not precede"):
        qe.load_history(ledger, QUEST_ID)


def test_concurrent_duplicate_event_id_only_appends_once(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())
    event = child_event("QEV-000002")

    def attempt(_):
        try:
            qe.append_event(event, QUEST_ID, ledger)
            return "appended"
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))

    assert results.count("appended") == 1
    assert results.count("rejected") == 1
    assert len(qe.load_history(ledger, QUEST_ID)) == 2


def test_cli_dry_run_does_not_modify_ledger(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())
    before = ledger.read_bytes()

    event_file = tmp_path / "candidate.json"
    event_file.write_text(
        json.dumps(child_event("QEV-000002")),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/research_control/quest_events.py"),
            "--quest-id",
            QUEST_ID,
            "--ledger-path",
            str(ledger),
            "--dry-run",
            str(event_file),
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "VALID QEV-000002" in result.stdout
    assert ledger.read_bytes() == before


def test_append_refuses_ledger_without_final_newline(tmp_path):
    ledger = tmp_path / "events.jsonl"
    ledger.write_text(
        json.dumps(root_event()),
        encoding="utf-8",
    )
    before = ledger.read_bytes()

    with pytest.raises(ValueError, match="newline"):
        qe.append_event(child_event("QEV-000002"), QUEST_ID, ledger)

    assert ledger.read_bytes() == before

def test_generated_id_append_assigns_next_id(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())

    fields = child_event("placeholder")
    fields.pop("event_id")
    original_fields = dict(fields)

    generated_id = qe.append_event_with_generated_id(
        fields, QUEST_ID, ledger
    )

    assert generated_id == "QEV-000002"
    assert "event_id" not in fields
    assert fields == original_fields

    history = qe.load_history(ledger, QUEST_ID)
    assert [event["event_id"] for event in history] == [
        "QEV-000001",
        "QEV-000002",
    ]


def test_concurrent_generated_id_appends_are_unique(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())

    def attempt(number):
        fields = child_event("placeholder")
        fields.pop("event_id")
        fields["description"] = f"Synthetic concurrent event {number}"

        return qe.append_event_with_generated_id(
            fields, QUEST_ID, ledger
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        generated_ids = list(pool.map(attempt, [1, 2]))

    assert sorted(generated_ids) == [
        "QEV-000002",
        "QEV-000003",
    ]

    history = qe.load_history(ledger, QUEST_ID)
    assert len(history) == 3
    assert len({event["event_id"] for event in history}) == 3
def test_next_event_id_rejects_exhausted_sequence():
    history = [child_event("QEV-999999")]

    with pytest.raises(ValueError, match="exhausted"):
        qe.next_event_id(history)


def test_generated_id_append_rejects_supplied_event_id(tmp_path):
    ledger = tmp_path / "events.jsonl"
    write_ledger(ledger, root_event())
    before = ledger.read_bytes()

    fields = child_event("QEV-000002")

    with pytest.raises(ValueError, match="Do not supply event_id"):
        qe.append_event_with_generated_id(fields, QUEST_ID, ledger)

    assert ledger.read_bytes() == before