#!/usr/bin/env python3
"""Regression tests for evidence actor/status authority boundaries."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "research_control/tools/append_event.py"
sys.path.insert(0, str(ROOT))

from research_control.tools.append_event import append_record


def make_event(actor, status):
    return {
        "evidence_id": "EVID-999999",
        "timestamp": "2026-12-05T16:00:00Z",
        "source": {
            "title": "Synthetic integrity test",
            "locator": "TEST-ONLY",
            "access_method": "DIGITAL_TEXT",
        },
        "source_status": status,
        "literal_observation": "Synthetic test only; not historical evidence.",
        "claim_refs": [],
        "provenance": {
            "actor_type": actor,
            "actor": "regression-test",
            "platform": "joan-archive",
            "recorded_at": "2026-12-05T16:00:00Z",
        },
    }


def dry_run(record, ledger):
    with tempfile.TemporaryDirectory() as tmp:
        input_file = Path(tmp) / "event.json"
        input_file.write_text(json.dumps(record), encoding="utf-8")
        return subprocess.run(
            [
                "python3", str(TOOL), "evidence", str(input_file),
                "--dry-run", "--ledger-path", str(ledger),
            ],
            capture_output=True,
            text=True,
        )


def rejected(actor):
    record = make_event(actor, "PRIMARY_VERIFIED")
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "evidence_events.jsonl"

        try:
            append_record("evidence", record, ledger=ledger)
        except ValueError as exc:
            assert "cannot assign PRIMARY_VERIFIED" in str(exc)
        else:
            raise AssertionError(f"{actor} append was accepted")

        result = dry_run(record, ledger)
        assert result.returncode != 0, f"{actor} dry-run was accepted"


def accepted(actor, status):
    record = make_event(actor, status)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "evidence_events.jsonl"
        append_record("evidence", record, ledger=ledger)

        saved = json.loads(ledger.read_text(encoding="utf-8"))
        assert saved["provenance"]["actor_type"] == actor
        assert saved["source_status"] == status

        result = dry_run(record, ledger)
        assert result.returncode == 0, result.stdout + result.stderr


def malformed_provenance_rejected():
    record = make_event("AI", "PRIMARY_READ")
    record["provenance"] = {"actor_type": "AI"}

    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "evidence_events.jsonl"
        try:
            append_record("evidence", record, ledger=ledger)
        except ValueError as exc:
            assert "provenance" in str(exc).lower(), str(exc)
        else:
            raise AssertionError("Malformed evidence provenance was accepted")

        assert not ledger.exists() or ledger.read_text(encoding="utf-8") == ""
        result = dry_run(record, ledger)
        assert result.returncode != 0, result.stdout + result.stderr


def main():
    malformed_provenance_rejected()
    rejected("AI")
    rejected("SYSTEM")
    accepted("AI", "PRIMARY_READ")
    accepted("HUMAN", "PRIMARY_VERIFIED")

    print("EVIDENCE AUTHORITY REGRESSION TESTS PASSED")
    print("AI/SYSTEM PRIMARY_VERIFIED rejected in append and dry-run.")
    print("AI PRIMARY_READ accepted.")
    print("HUMAN PRIMARY_VERIFIED accepted structurally.")
    print("Only temporary test ledgers used.")


if __name__ == "__main__":
    main()
