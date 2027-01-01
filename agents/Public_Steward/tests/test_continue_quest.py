import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.continue_quest import (
    continue_quest,
    start_research_cycle,
)
from tools.research_control.quest_events import load_history

QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"


class ContinueQuestTests(unittest.TestCase):

    def setUp(self):
        self.context = build_context()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        relative_ledger = (
            Path("research_queue") / "quests" / QUEST_ID / "events.jsonl"
        )
        self.ledger = self.root / relative_ledger
        self.ledger.parent.mkdir(parents=True)

        original_ledger = (
            Path("research_queue") / "quests" / QUEST_ID / "events.jsonl"
        )
        ledger_bytes = original_ledger.read_bytes()
        self.ledger.write_bytes(ledger_bytes)

        self.context["event_history"]["ledger_sha256"] = (
            hashlib.sha256(ledger_bytes).hexdigest()
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_starts_cycle_and_records_quest_event(self):
        result = start_research_cycle(self.context, root=self.root)

        self.assertEqual(result["status"], "CYCLE_STARTED")
        self.assertEqual(result["quest_id"], QUEST_ID)
        self.assertTrue(result["run_id"].startswith("RUN-"))

        history = load_history(self.ledger, QUEST_ID)
        event = history[-1]

        self.assertEqual(event["event_type"], "RESEARCH_CYCLE_STARTED")
        self.assertEqual(event["event_id"], result["event_id"])
        self.assertEqual(
            event["parent_event_id"],
            result["parent_event_id"],
        )
        self.assertEqual(event["details"]["run_id"], result["run_id"])
        self.assertEqual(event["details"]["status"], "STARTED")

    def test_records_starting_context_fingerprints(self):
        result = start_research_cycle(self.context, root=self.root)

        history = load_history(self.ledger, QUEST_ID)
        event = history[-1]

        fingerprints = event["details"]["context_fingerprints"]

        self.assertTrue(fingerprints)
        self.assertTrue(
            any(
                item["group"] == "quest_documents"
                for item in fingerprints
            )
        )

        self.assertTrue(
            any(
                item["group"] == "research_knowledge_documents"
                for item in fingerprints
            )
        )
        self.assertTrue(
            all(
                len(item["sha256"]) == 64
                for item in fingerprints
            )
        )

    def test_non_read_only_context_is_rejected(self):
        context = dict(self.context)
        context["mode"] = "WRITE"

        original_bytes = self.ledger.read_bytes()

        with self.assertRaisesRegex(ValueError, "READ_ONLY"):
            start_research_cycle(context, root=self.root)

        self.assertEqual(self.ledger.read_bytes(), original_bytes)

    def test_changed_ledger_requires_fresh_context(self):
        with self.ledger.open("ab") as handle:
            handle.write(b"\n")

        with self.assertRaisesRegex(ValueError, "changed"):
            start_research_cycle(self.context, root=self.root)

    def test_missing_quest_history_is_rejected(self):
        context = dict(self.context)
        context["event_history"] = {}

        with self.assertRaisesRegex(ValueError, "history"):
            start_research_cycle(context, root=self.root)

    def test_incorrect_quest_ledger_path_is_rejected(self):
        context = dict(self.context)
        context["event_history"] = dict(context["event_history"])
        context["event_history"]["ledger_path"] = "research_queue/events.jsonl"

        with self.assertRaisesRegex(ValueError, "ledger path"):
            start_research_cycle(context, root=self.root)

    def test_cycle_does_not_claim_search_or_workbench_permissions(self):
        result = start_research_cycle(self.context, root=self.root)

        self.assertFalse(result["permissions"]["execute_public_searches"])
        self.assertFalse(result["permissions"]["inspect_sources"])
        self.assertFalse(result["permissions"]["write_quest_documents"])
        self.assertFalse(result["permissions"]["promote_claims"])

    def test_continue_quest_connects_cycle_and_handoff(self):
        fresh_context = {"mode": "READ_ONLY", "quest_id": QUEST_ID}
        fake_handoff = {
            "status": "PROPOSED_NOT_EXECUTED",
            "quest_id": QUEST_ID,
            "evidence_status": "NOT_EVIDENCE",
            "question_results": [],
        }
        fake_model = object()

        with patch(
            "agents.Public_Steward.continue_quest.build_context",
            return_value=fresh_context,
        ) as context_builder, patch(
            "agents.Public_Steward.continue_quest.run_research_handoff",
            return_value=fake_handoff,
        ) as handoff_runner:
            result = continue_quest(
                self.context,
                fake_model,
                root=self.root,
            )

        context_builder.assert_called_once_with(
            root=self.root.resolve(),
            quest_id=QUEST_ID,
        )
        handoff_runner.assert_called_once_with(
            fresh_context,
            fake_model,
            root=self.root.resolve(),
        )

        self.assertEqual(result["status"], fake_handoff["status"])
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertTrue(result["cycle"]["run_id"].startswith("RUN-"))
        self.assertTrue(result["cycle"]["start_event_id"].startswith("QEV-"))

if __name__ == "__main__":
    unittest.main()
