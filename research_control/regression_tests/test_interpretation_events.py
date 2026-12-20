#!/usr/bin/env python3
"""Synthetic tests for append-only interpretation history."""

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path

from tools.research_control.interpretation_events import (
    append_event,
    current_state,
    load_history,
)


def event(
    event_id,
    *,
    action="ASSESSMENT_RECORDED",
    previous_event_id="",
    previous_status="NONE",
    new_status="UNRESOLVED",
    interpretation_id="INT-aaaaaaaaaaaa",
):
    return {
        "event_id": event_id,
        "interpretation_id": interpretation_id,
        "timestamp": "2026-11-22T12:00:00Z",
        "action": action,
        "previous_event_id": previous_event_id,
        "previous_status": previous_status,
        "new_status": new_status,
        "interpretation": "Synthetic interpretation for regression testing.",
        "reason": "Synthetic reason; not historical evidence.",
        "supporting_basis": [],
        "contradicting_basis": [],
        "alternative_interpretations": ["Synthetic alternative."],
        "uncertainty": ["Synthetic uncertainty."],
        "claim_refs": [],
        "evidence_refs": [],
        "source_refs": [],
        "next_test": "Synthetic next test.",
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "interpretation-regression-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:00:00Z",
        },
    }


class InterpretationEventTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.temp.name) / "interpretations.jsonl"

    def tearDown(self):
        self.temp.cleanup()

    def test_first_event_and_replay(self):
        first = event("INT-EVT-000000000001")
        append_event(first, self.ledger)

        history = load_history(self.ledger)
        state = current_state(self.ledger)

        self.assertEqual(len(history), 1)
        self.assertEqual(
            state["INT-aaaaaaaaaaaa"]["new_status"], "UNRESOLVED"
        )

    def test_revision_preserves_prior_event(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="SUPPORTED",
        )
        append_event(first, self.ledger)
        original_bytes = self.ledger.read_bytes()

        second = event(
            "INT-EVT-000000000002",
            previous_event_id=first["event_id"],
            previous_status="SUPPORTED",
            new_status="CONTRADICTED",
        )
        append_event(second, self.ledger)

        history = load_history(self.ledger)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0], first)
        self.assertTrue(self.ledger.read_bytes().startswith(original_bytes))
        self.assertEqual(
            current_state(self.ledger)["INT-aaaaaaaaaaaa"]["new_status"],
            "CONTRADICTED",
        )

    def test_reopening_preserves_contradiction(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="CONTRADICTED",
        )
        append_event(first, self.ledger)

        reopened = event(
            "INT-EVT-000000000002",
            action="REOPENED",
            previous_event_id=first["event_id"],
            previous_status="CONTRADICTED",
            new_status="UNRESOLVED",
        )
        append_event(reopened, self.ledger)

        history = load_history(self.ledger)
        self.assertEqual(history[0]["new_status"], "CONTRADICTED")
        self.assertEqual(history[1]["action"], "REOPENED")
        self.assertEqual(
            current_state(self.ledger)["INT-aaaaaaaaaaaa"]["new_status"],
            "UNRESOLVED",
        )

    def test_interleaved_interpretations_replay_independently(self):
        first_a = event("INT-EVT-000000000001")
        first_b = event(
            "INT-EVT-000000000002",
            interpretation_id="INT-bbbbbbbbbbbb",
        )
        second_a = event(
            "INT-EVT-000000000003",
            previous_event_id=first_a["event_id"],
            previous_status="UNRESOLVED",
            new_status="SUPPORTED",
        )

        append_event(first_a, self.ledger)
        append_event(first_b, self.ledger)
        append_event(second_a, self.ledger)

        history = load_history(self.ledger)
        state = current_state(self.ledger)

        self.assertEqual(len(history), 3)
        self.assertEqual(
            state["INT-aaaaaaaaaaaa"]["event_id"],
            second_a["event_id"],
        )
        self.assertEqual(
            state["INT-aaaaaaaaaaaa"]["new_status"],
            "SUPPORTED",
        )
        self.assertEqual(
            state["INT-bbbbbbbbbbbb"]["event_id"],
            first_b["event_id"],
        )
        self.assertEqual(
            state["INT-bbbbbbbbbbbb"]["new_status"],
            "UNRESOLVED",
        )

    def test_competing_writers_cannot_append_two_successors(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="UNRESOLVED",
        )
        append_event(first, self.ledger)

        barrier = Barrier(2)

        candidate_a = event(
            "INT-EVT-000000000002",
            previous_event_id=first["event_id"],
            previous_status="UNRESOLVED",
            new_status="SUPPORTED",
        )
        candidate_b = event(
            "INT-EVT-000000000003",
            previous_event_id=first["event_id"],
            previous_status="UNRESOLVED",
            new_status="CONTRADICTED",
        )

        def attempt(candidate):
            barrier.wait()
            try:
                append_event(candidate, self.ledger)
                return ("accepted", candidate["event_id"])
            except ValueError:
                return ("rejected", candidate["event_id"])

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                attempt,
                [candidate_a, candidate_b],
            ))

        self.assertEqual(
            sorted(result[0] for result in results),
            ["accepted", "rejected"],
        )

        history = load_history(self.ledger)
        state = current_state(self.ledger)

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["event_id"], first["event_id"])
        self.assertIn(
            history[1]["event_id"],
            {candidate_a["event_id"], candidate_b["event_id"]},
        )
        self.assertEqual(
            state["INT-aaaaaaaaaaaa"]["event_id"],
            history[1]["event_id"],
        )

    def test_skipped_predecessor_rejected_without_write(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="SUPPORTED",
        )
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        invalid = event(
            "INT-EVT-000000000002",
            previous_event_id="INT-EVT-ffffffffffff",
            previous_status="SUPPORTED",
            new_status="CONTRADICTED",
        )

        with self.assertRaises(ValueError):
            append_event(invalid, self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)

    def test_wrong_previous_status_rejected_without_write(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="SUPPORTED",
        )
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        invalid = event(
            "INT-EVT-000000000002",
            previous_event_id=first["event_id"],
            previous_status="UNRESOLVED",
            new_status="CONTRADICTED",
        )

        with self.assertRaises(ValueError):
            append_event(invalid, self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)

    def test_duplicate_event_id_rejected_without_write(self):
        first = event("INT-EVT-000000000001")
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        duplicate = dict(first)
        with self.assertRaises(ValueError):
            append_event(duplicate, self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)

    def test_reopening_unresolved_interpretation_rejected(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="UNRESOLVED",
        )
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        invalid = event(
            "INT-EVT-000000000002",
            action="REOPENED",
            previous_event_id=first["event_id"],
            previous_status="UNRESOLVED",
            new_status="UNRESOLVED",
        )

        with self.assertRaises(ValueError):
            append_event(invalid, self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)

    def test_malformed_existing_history_blocks_append(self):
        self.ledger.write_text('{"event_id": "broken"}\n', encoding="utf-8")
        before = self.ledger.read_bytes()

        with self.assertRaises(ValueError):
            append_event(event("INT-EVT-000000000001"), self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)

    def test_invalid_schema_record_rejected(self):
        invalid = event("INT-EVT-000000000001")
        invalid["unexpected_field"] = "not permitted"

        with self.assertRaises(ValueError):
            append_event(invalid, self.ledger)

        self.assertFalse(self.ledger.exists())

    def test_reopen_cannot_claim_a_directional_status(self):
        first = event(
            "INT-EVT-000000000001",
            new_status="SUPPORTED",
        )
        append_event(first, self.ledger)
        before = self.ledger.read_bytes()

        invalid = event(
            "INT-EVT-000000000002",
            action="REOPENED",
            previous_event_id=first["event_id"],
            previous_status="SUPPORTED",
            new_status="CONTRADICTED",
        )

        with self.assertRaises(ValueError):
            append_event(invalid, self.ledger)

        self.assertEqual(self.ledger.read_bytes(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
