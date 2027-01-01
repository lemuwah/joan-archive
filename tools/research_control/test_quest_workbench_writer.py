import json
from pathlib import Path

import pytest

from tools.research_control import quest_workbench_writer as writer
from tools.research_control.quest_events import load_history


QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


@pytest.fixture
def quest(tmp_path, monkeypatch):
    root = tmp_path / "research_queue" / "quests" / QUEST_ID
    root.mkdir(parents=True)
    (root / "corrections").mkdir()
    monkeypatch.setattr(writer, "ROOT", tmp_path)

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
    ledger.write_text(
        json.dumps(root_event) + "\n",
        encoding="utf-8",
    )
    return root, ledger


def test_workbench_update_preserves_old_version_and_records_event(quest):
    root, ledger = quest
    target = root / "knows.md"
    old_content = "# Previous knowledge\n"
    target.write_text(old_content, encoding="utf-8")

    result = writer.update_workbench(
        QUEST_ID,
        "knows.md",
        "# Revised working knowledge\n",
        "Test revision",
        ledger,
    )

    assert target.read_text(encoding="utf-8") == "# Revised working knowledge\n"
    snapshot = root / result["snapshot"]
    assert snapshot.read_text(encoding="utf-8") == old_content

    history = load_history(ledger, QUEST_ID)
    assert len(history) == 2
    assert history[-1]["event_type"] == "QUEST_WORKBENCH_UPDATED"
    assert history[-1]["parent_event_id"] == "QEV-000001"
    assert history[-1]["details"]["evidence_promotion"] is False


def test_protected_quest_file_cannot_be_updated(quest):
    root, ledger = quest
    (root / "QUEST.md").write_text("Protected\n", encoding="utf-8")

    with pytest.raises(ValueError):
        writer.update_workbench(
            QUEST_ID, "QUEST.md", "Changed\n", "Test", ledger
        )

    assert (root / "QUEST.md").read_text(encoding="utf-8") == "Protected\n"


def test_unknown_or_new_workbench_cannot_be_created(quest):
    root, ledger = quest

    with pytest.raises(ValueError):
        writer.update_workbench(
            QUEST_ID, "invented.md", "New file\n", "Test", ledger
        )

    assert not (root / "invented.md").exists()


def test_failed_event_recording_restores_workbench(quest, monkeypatch):
    root, ledger = quest
    target = root / "thinks.md"
    old_content = "# Original thought\n"
    target.write_text(old_content, encoding="utf-8")

    def fail_event(*args, **kwargs):
        raise OSError("Simulated event failure")

    monkeypatch.setattr(writer, "append_event_with_generated_id", fail_event)

    with pytest.raises(RuntimeError, match="was restored"):
        writer.update_workbench(
            QUEST_ID,
            "thinks.md",
            "# New thought\n",
            "Test failure recovery",
            ledger,
        )

    assert target.read_text(encoding="utf-8") == old_content
    snapshots = list((root / "workbench_history" / "thinks.md").glob("*.bak"))
    assert len(snapshots) == 1
    assert snapshots[0].read_text(encoding="utf-8") == old_content
    assert len(load_history(ledger, QUEST_ID)) == 1


def valid_receipt():
    return {
        "affected_artifact": "thinks.md",
        "prior_state": "Earlier interpretation",
        "defect": "New source contradicts the interpretation",
        "source_references": ["TEST-SOURCE-001"],
        "proposed_disposition": "Revise the interpretation",
        "uncertainty": "Further corroboration is needed",
        "author": "Stewie",
        "review_status": "PROPOSED",
    }


def test_correction_receipt_is_created_and_event_recorded(quest):
    root, ledger = quest

    result = writer.append_correction(
        QUEST_ID, "CORR-TEST-001", valid_receipt(), ledger
    )

    receipt = root / result["receipt"]
    assert receipt.is_file()
    content = receipt.read_text(encoding="utf-8")
    assert "Earlier interpretation" in content
    assert "TEST-SOURCE-001" in content
    assert "PROPOSED" in content

    history = load_history(ledger, QUEST_ID)
    assert len(history) == 2
    assert history[-1]["event_type"] == "QUEST_CORRECTION_RECEIPT_ADDED"
    assert history[-1]["details"]["public_material_changed"] is False


def test_existing_correction_receipt_cannot_be_overwritten(quest):
    root, ledger = quest

    writer.append_correction(
        QUEST_ID, "CORR-TEST-002", valid_receipt(), ledger
    )
    receipt = root / "corrections" / "CORR-TEST-002.md"
    original = receipt.read_bytes()

    with pytest.raises(FileExistsError):
        writer.append_correction(
            QUEST_ID, "CORR-TEST-002", valid_receipt(), ledger
        )

    assert receipt.read_bytes() == original
    assert len(load_history(ledger, QUEST_ID)) == 2


def test_missing_correction_fields_are_rejected(quest):
    root, ledger = quest
    incomplete = valid_receipt()
    del incomplete["uncertainty"]

    with pytest.raises(ValueError, match="uncertainty"):
        writer.append_correction(
            QUEST_ID, "CORR-TEST-003", incomplete, ledger
        )

    assert not (root / "corrections" / "CORR-TEST-003.md").exists()


def test_failed_correction_event_does_not_delete_receipt(quest, monkeypatch):
    root, ledger = quest

    def fail_event(*args, **kwargs):
        raise OSError("Simulated event failure")

    monkeypatch.setattr(writer, "append_event_with_generated_id", fail_event)

    with pytest.raises(RuntimeError, match="remains preserved"):
        writer.append_correction(
            QUEST_ID, "CORR-TEST-004", valid_receipt(), ledger
        )

    receipt = root / "corrections" / "CORR-TEST-004.md"
    assert receipt.is_file()
    assert "Earlier interpretation" in receipt.read_text(encoding="utf-8")
    assert len(load_history(ledger, QUEST_ID)) == 1


def test_wrong_quest_is_rejected(quest):
    with pytest.raises(ValueError):
        writer.update_workbench(
            "QUEST-OTHER-001", "knows.md", "Text\n", "Test"
        )

def _make_directory_symlink(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Directory symlinks unavailable on this system: {exc}")


def test_external_event_ledger_is_rejected(quest, tmp_path):
    root, ledger = quest
    target = root / "knows.md"
    target.write_text("Original\\n", encoding="utf-8")
    external_ledger = tmp_path / "outside-events.jsonl"
    external_ledger.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="only this Quest"):
        writer.update_workbench(
            QUEST_ID, "knows.md", "Changed\\n", "Test", external_ledger
        )

    assert target.read_text(encoding="utf-8") == "Original\\n"
    assert len(load_history(ledger, QUEST_ID)) == 1


def test_symlinked_workbench_history_directory_is_rejected(quest, tmp_path):
    root, ledger = quest
    (root / "knows.md").write_text("Original\\n", encoding="utf-8")
    outside = tmp_path / "outside-history"
    outside.mkdir()
    _make_directory_symlink(root / "workbench_history", outside)

    with pytest.raises(ValueError, match="Symlink"):
        writer.update_workbench(
            QUEST_ID, "knows.md", "Changed\\n", "Test", ledger
        )

    assert (root / "knows.md").read_text(encoding="utf-8") == "Original\\n"
    assert list(outside.iterdir()) == []


def test_symlinked_per_workbench_history_directory_is_rejected(quest, tmp_path):
    root, ledger = quest
    (root / "knows.md").write_text("Original\\n", encoding="utf-8")
    history = root / "workbench_history"
    history.mkdir()
    outside = tmp_path / "outside-snapshots"
    outside.mkdir()
    _make_directory_symlink(history / "knows.md", outside)

    with pytest.raises(ValueError, match="Symlink"):
        writer.update_workbench(
            QUEST_ID, "knows.md", "Changed\\n", "Test", ledger
        )

    assert (root / "knows.md").read_text(encoding="utf-8") == "Original\\n"
    assert list(outside.iterdir()) == []


def test_symlinked_corrections_directory_is_rejected(quest, tmp_path):
    root, ledger = quest
    corrections = root / "corrections"
    corrections.rmdir()
    outside = tmp_path / "outside-corrections"
    outside.mkdir()
    _make_directory_symlink(corrections, outside)

    with pytest.raises(ValueError, match="Symlink"):
        writer.append_correction(
            QUEST_ID, "CORR-TEST-005", valid_receipt(), ledger
        )

    assert list(outside.iterdir()) == []
    assert len(load_history(ledger, QUEST_ID)) == 1


def test_superseding_correction_preserves_earlier_receipt(quest):
    root, ledger = quest

    first = writer.append_correction(
        QUEST_ID, "CORR-TEST-006", valid_receipt(), ledger
    )
    first_path = root / first["receipt"]
    original_first_bytes = first_path.read_bytes()

    revised = valid_receipt()
    revised["prior_state"] = "The earlier interpretation in CORR-TEST-006"
    revised["proposed_disposition"] = "Supersede the earlier interpretation"
    revised["supersedes"] = "CORR-TEST-006"

    second = writer.append_correction(
        QUEST_ID, "CORR-TEST-007", revised, ledger
    )
    second_path = root / second["receipt"]

    assert first_path.read_bytes() == original_first_bytes
    assert second_path.is_file()
    assert "## Supersedes" in second_path.read_text(encoding="utf-8")
    assert "CORR-TEST-006" in second_path.read_text(encoding="utf-8")

    history = load_history(ledger, QUEST_ID)
    assert len(history) == 3
    assert history[-1]["event_type"] == "QUEST_CORRECTION_RECEIPT_ADDED"
    assert history[-1]["details"]["supersedes"] == "CORR-TEST-006"

def test_append_workbench_preserves_existing_content_and_records_event(quest):
    root, ledger = quest
    target = root / "thinks.md"
    original = "# Existing research thoughts\n"
    target.write_text(original, encoding="utf-8")

    result = writer.append_workbench(
        QUEST_ID,
        "thinks.md",
        "THINKING",
        "AI_PROPOSAL",
        "A possible new research direction.",
        "Explore an unresolved question.",
        ["TEST-SOURCE-001"],
        ledger,
    )

    content = target.read_text(encoding="utf-8")
    assert content.startswith(original)
    assert "A possible new research direction." in content
    assert "AI_PROPOSAL" in content
    assert "TEST-SOURCE-001" in content

    snapshot = root / result["snapshot"]
    assert snapshot.read_text(encoding="utf-8") == original

    history = load_history(ledger, QUEST_ID)
    assert len(history) == 2
    event = history[-1]
    assert event["event_type"] == "QUEST_WORKBENCH_ENTRY_APPENDED"
    assert event["parent_event_id"] == "QEV-000001"
    assert event["details"]["evidence_promotion"] is False
    assert event["details"]["public_material_changed"] is False


def test_append_workbench_rejects_unapproved_file_and_status(quest):
    root, ledger = quest
    target = root / "thinks.md"
    target.write_text("# Original\n", encoding="utf-8")

    with pytest.raises(ValueError, match="not writable"):
        writer.append_workbench(
            QUEST_ID, "QUEST.md", "NOTE", "UNKNOWN",
            "Text", "Test", ledger=ledger,
        )

    with pytest.raises(ValueError, match="Unsupported epistemic status"):
        writer.append_workbench(
            QUEST_ID, "thinks.md", "NOTE", "AUTOMATICALLY_VERIFIED",
            "Text", "Test", ledger=ledger,
        )

    assert target.read_text(encoding="utf-8") == "# Original\n"
    assert len(load_history(ledger, QUEST_ID)) == 1


def test_append_workbench_rejects_empty_body_or_rationale(quest):
    root, ledger = quest
    target = root / "thinks.md"
    target.write_text("# Original\n", encoding="utf-8")

    with pytest.raises(ValueError, match="body"):
        writer.append_workbench(
            QUEST_ID, "thinks.md", "NOTE", "UNKNOWN",
            " ", "Test", ledger=ledger,
        )

    with pytest.raises(ValueError, match="rationale"):
        writer.append_workbench(
            QUEST_ID, "thinks.md", "NOTE", "UNKNOWN",
            "Some text", " ", ledger=ledger,
        )

    assert target.read_text(encoding="utf-8") == "# Original\n"
    assert len(load_history(ledger, QUEST_ID)) == 1


def test_failed_append_event_restores_workbench(quest, monkeypatch):
    root, ledger = quest
    target = root / "thinks.md"
    original = "# Original thoughts\n"
    target.write_text(original, encoding="utf-8")

    def fail_event(*args, **kwargs):
        raise OSError("Simulated event failure")

    monkeypatch.setattr(writer, "append_event_with_generated_id", fail_event)

    with pytest.raises(RuntimeError, match="was restored"):
        writer.append_workbench(
            QUEST_ID,
            "thinks.md",
            "THINKING",
            "AI_PROPOSAL",
            "A new thought.",
            "Test failure recovery",
            ledger=ledger,
        )

    assert target.read_text(encoding="utf-8") == original
    snapshots = list((root / "workbench_history" / "thinks.md").glob("*.bak"))
    assert len(snapshots) == 1
    assert snapshots[0].read_text(encoding="utf-8") == original
    assert len(load_history(ledger, QUEST_ID)) == 1
