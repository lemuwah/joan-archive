from pathlib import Path
import json

import orchestrate


def test_daily_run_does_not_load_or_generate_retired_model_profiles(
    tmp_path, monkeypatch
):
    sweep = tmp_path / "sweep.jsonl"
    sweep.write_text("")

    profile_file = Path(orchestrate.__file__).with_name("model_profiles.json")
    original_read_text = Path.read_text

    def guarded_read_text(path, *args, **kwargs):
        if path == profile_file:
            raise AssertionError("Retired model profiles must not be loaded")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_read_text)

    events = []

    def fake_record_event(**kwargs):
        event_id = f"TEST-EVENT-{len(events) + 1}"
        events.append(kwargs)
        return {"event_id": event_id}

    def fake_write_logic(role, date, records, leads, output_dir, role_output):
        output_dir.mkdir(parents=True, exist_ok=True)
        report = output_dir / f"{role}.md"
        report.write_text(f"# {role} — {date}\n")
        return report

    def fake_generate_search_targets(**kwargs):
        return {"generated": [], "deferred": []}

    monkeypatch.setattr(orchestrate, "record_event", fake_record_event)
    monkeypatch.setattr(orchestrate, "write_logic", fake_write_logic)
    monkeypatch.setattr(
        orchestrate, "generate_search_targets", fake_generate_search_targets
    )

    output = orchestrate.run(
        date="2099-01-02",
        sweep_path=sweep,
        output_root=tmp_path / "runs",
        role_output=tmp_path / "role-snapshots",
        target_file=tmp_path / "targets.jsonl",
        event_file=tmp_path / "events.jsonl",
    )

    expected_roles = [
        "explorer",
        "archivist",
        "hostile_review",
        "synthesizer",
    ]
    summary = json.loads((output / "run_summary.json").read_text())

    assert [event["agent"] for event in events] == [
        "EXPLORER",
        "ARCHIVIST",
        "HOSTILE_REVIEW",
        "SYNTHESIZER",
    ]
    assert summary["roles"] == expected_roles
    assert "model_result_vocabulary_matches" not in summary
    assert not (output / "models").exists()
    assert not (tmp_path / "role-snapshots" / "agents" / "models").exists()
