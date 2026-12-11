#!/usr/bin/env python3
"""Regression tests for claim actor/status authority boundaries."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "research_control/tools/append_event.py"
sys.path.insert(0, str(ROOT))

from research_control.tools.append_event import append_record


def make_claim(actor, status="PROPOSED", source_status="PRIMARY_READ"):
    return {
        "claim_id": "CLAIM-999999",
        "created_at": "2026-12-05T16:00:00Z",
        "claim_text": "Synthetic integrity test; not a historical assertion.",
        "claim_type": "FACTUAL",
        "source_status": source_status,
        "status": status,
        "provenance": {
            "actor_type": actor,
            "actor": "claim-authority-regression-test",
            "platform": "joan-archive",
            "recorded_at": "2026-12-05T16:00:00Z",
        },
    }


def dry_run(record, ledger):
    with tempfile.TemporaryDirectory() as tmp:
        input_file = Path(tmp) / "claim.json"
        input_file.write_text(json.dumps(record), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable, str(TOOL), "claim", str(input_file),
                "--dry-run", "--ledger-path", str(ledger),
            ],
            capture_output=True,
            text=True,
        )


def rejected(actor, status, source_status, expected_error):
    record = make_claim(actor, status, source_status)

    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "claims.jsonl"

        try:
            append_record("claim", record, ledger=ledger)
        except ValueError as exc:
            assert expected_error in str(exc), str(exc)
        else:
            raise AssertionError(f"{actor} append was accepted")

        assert not ledger.exists() or ledger.read_text() == ""

        result = dry_run(record, ledger)
        assert result.returncode != 0
        assert expected_error in result.stderr, result.stderr


def accepted(actor, status, source_status="PRIMARY_READ"):
    record = make_claim(actor, status, source_status)

    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "claims.jsonl"
        append_record("claim", record, ledger=ledger)

        saved = json.loads(ledger.read_text(encoding="utf-8"))
        assert saved["provenance"]["actor_type"] == actor
        assert saved["status"] == status

        result = dry_run(record, ledger)
        assert result.returncode == 0, result.stdout + result.stderr


def malformed_provenance_rejected():
    record = make_claim("AI")
    record["provenance"] = {"actor_type": "AI"}

    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "claims.jsonl"
        try:
            append_record("claim", record, ledger=ledger)
        except ValueError as exc:
            assert "provenance" in str(exc).lower(), str(exc)
        else:
            raise AssertionError("Malformed claim provenance was accepted")

        assert not ledger.exists() or ledger.read_text(encoding="utf-8") == ""
        result = dry_run(record, ledger)
        assert result.returncode != 0, result.stdout + result.stderr


def main():
    malformed_provenance_rejected()
    for actor in ("AI", "SYSTEM"):
        rejected(
            actor, "VERIFIED", "PRIMARY_READ",
            "cannot assign claim status VERIFIED",
        )
        rejected(
            actor, "PROPOSED", "PRIMARY_VERIFIED",
            "cannot assign PRIMARY_VERIFIED",
        )

    accepted("AI", "PROPOSED")
    accepted("AI", "PROVISIONALLY_SUPPORTED")
    accepted("HUMAN", "VERIFIED", "PRIMARY_VERIFIED")

    print("CLAIM AUTHORITY REGRESSION TESTS PASSED")
    print("AI/SYSTEM verification blocked in append and dry-run.")
    print("AI proposals and provisional claims accepted.")
    print("HUMAN verification accepted structurally.")
    print("Only temporary test ledgers used.")


if __name__ == "__main__":
    main()
