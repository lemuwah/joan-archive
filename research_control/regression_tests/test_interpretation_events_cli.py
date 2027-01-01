#!/usr/bin/env python3
"""Isolated tests for the interpretation history CLI."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools.research_control.interpretation_events import append_event
from tools.research_control.interpretation_events_cli import (
    command_append,
    command_history,
    command_list,
)


def make_event(
    event_id="INT-EVT-000000000001",
    *,
    previous_event_id="",
    previous_status="NONE",
    new_status="UNRESOLVED",
):
    return {
        "event_id": event_id,
        "interpretation_id": "INT-aaaaaaaaaaaa",
        "timestamp": "2026-11-22T12:00:00Z",
        "action": "ASSESSMENT_RECORDED",
        "previous_event_id": previous_event_id,
        "previous_status": previous_status,
        "new_status": new_status,
        "interpretation": "Synthetic CLI test interpretation.",
        "reason": "Synthetic test only.",
        "supporting_basis": [],
        "contradicting_basis": [],
        "alternative_interpretations": ["Another possibility."],
        "uncertainty": ["Test uncertainty."],
        "claim_refs": [],
        "evidence_refs": [],
        "source_refs": [],
        "next_test": "Run another synthetic test.",
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "cli-regression-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:00:00Z",
        },
    }


class InterpretationCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = self.root / "interpretations.jsonl"
        self.event_file = self.root / "event.json"

    def tearDown(self):
        self.temp.cleanup()

    def write_event(self, record):
        self.event_file.write_text(
            json.dumps(record), encoding="utf-8"
        )

    def test_list_empty_ledger_does_not_create_file(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = command_list(self.ledger)

        self.assertEqual(result, 0)
        self.assertIn("No interpretation history", output.getvalue())
        self.assertFalse(self.ledger.exists())

    def test_list_shows_latest_working_status(self):
        record = make_event(new_status="SUPPORTED")
        append_event(record, self.ledger)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = command_list(self.ledger)

        self.assertEqual(result, 0)
        self.assertIn("SUPPORTED", output.getvalue())
        self.assertIn("NOT VERIFIED FACTS", output.getvalue())

    def test_history_shows_all_revisions(self):
        first = make_event()
        append_event(first, self.ledger)

        second = make_event(
            "INT-EVT-000000000002",
            previous_event_id=first["event_id"],
            previous_status="UNRESOLVED",
            new_status="SUPPORTED",
        )
        append_event(second, self.ledger)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = command_history(
                self.ledger, "INT-aaaaaaaaaaaa"
            )

        self.assertEqual(result, 0)
        self.assertIn("Revision 1", output.getvalue())
        self.assertIn("Revision 2", output.getvalue())

    def test_dry_run_does_not_change_ledger(self):
        record = make_event()
        self.write_event(record)
        before = b""

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = command_append(
                self.ledger, self.event_file, dry_run=True
            )

        self.assertEqual(result, 0)
        self.assertFalse(self.ledger.exists())
        self.assertIn("No production ledger was modified", output.getvalue())

    def test_append_writes_valid_event(self):
        record = make_event()
        self.write_event(record)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = command_append(
                self.ledger, self.event_file, dry_run=False
            )

        self.assertEqual(result, 0)
        self.assertEqual(len(self.ledger.read_text().splitlines()), 1)

    def test_stale_predecessor_is_rejected(self):
        first = make_event()
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        stale = make_event(
            "INT-EVT-000000000002",
            previous_event_id="INT-EVT-ffffffffffff",
            previous_status="UNRESOLVED",
            new_status="CONTRADICTED",
        )
        self.write_event(stale)

        with self.assertRaises(ValueError):
            command_append(self.ledger, self.event_file, dry_run=True)

        self.assertEqual(self.ledger.read_bytes(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
