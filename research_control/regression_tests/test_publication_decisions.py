#!/usr/bin/env python3
"""Synthetic tests for append-only publication decisions."""

import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest
from pathlib import Path

from tools.research_control.interpretation_events import append_event as append_interpretation
from tools.research_control.publication_decisions import (
    append_decision,
    current_state,
    load_history,
    is_currently_publishable,
)


INTERPRETATION_ID = "INT-aaaaaaaaaaaa"
INTERPRETATION_EVENT_ID = "INT-EVT-000000000001"
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64


def interpretation_event():
    return {
        "event_id": INTERPRETATION_EVENT_ID,
        "interpretation_id": INTERPRETATION_ID,
        "timestamp": "2026-11-22T12:00:00Z",
        "action": "ASSESSMENT_RECORDED",
        "previous_event_id": "",
        "previous_status": "NONE",
        "new_status": "UNRESOLVED",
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
            "actor": "publication-regression-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:00:00Z",
        },
    }


def decision(
    event_id,
    *,
    decision_id="PUBDEC-aaaaaaaaaaaa",
    action="CLASSIFICATION_RECORDED",
    previous_event_id="",
    previous_classification="NONE",
    new_classification="AUTO_PUBLIC",
    digest=DIGEST_A,
    scope=None,
    approval=None,
    actor_type="SYSTEM",
):
    return {
        "event_id": event_id,
        "decision_id": decision_id,
        "timestamp": "2026-11-22T12:05:00Z",
        "action": action,
        "previous_event_id": previous_event_id,
        "previous_classification": previous_classification,
        "new_classification": new_classification,
        "interpretation_id": INTERPRETATION_ID,
        "interpretation_event_id": INTERPRETATION_EVENT_ID,
        "content_digest": digest,
        "content_scope": scope or ["interpretation.summary"],
        "reason": "Synthetic publication decision; not historical evidence.",
        "policy_version": "synthetic-test-policy-1",
        "approval": approval or {
            "approval_reference": "",
            "approved_by": "",
            "content_digest": "",
            "content_scope": [],
        },
        "provenance": {
            "actor_type": actor_type,
            "actor": "synthetic-test-actor",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:05:00Z",
        },
    }


class PublicationDecisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.publication_ledger = root / "publication.jsonl"
        self.interpretation_ledger = root / "interpretations.jsonl"

        append_interpretation(
            interpretation_event(),
            self.interpretation_ledger,
        )

    def tearDown(self):
        self.temp.cleanup()

    def append(self, record):
        append_decision(
            record,
            self.publication_ledger,
            self.interpretation_ledger,
        )

    def test_initial_classification_and_replay(self):
        first = decision("PUB-EVT-000000000001")
        self.append(first)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        state = current_state(
            self.publication_ledger,
            self.interpretation_ledger,
        )

        self.assertEqual(len(history), 1)
        self.assertEqual(
            state["PUBDEC-aaaaaaaaaaaa"]["new_classification"],
            "AUTO_PUBLIC",
        )

    def test_auto_public_is_historical_only_not_currently_publishable(self):
        first = decision("PUB-EVT-000000000025")
        self.append(first)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["new_classification"], "AUTO_PUBLIC")

        result = is_currently_publishable(
            first["event_id"],
            first["decision_id"],
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertFalse(result)

    def test_approval_requires_matching_digest_and_scope(self):
        first = decision(
            "PUB-EVT-000000000001",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        approval = {
            "approval_reference": "SYNTHETIC-APPROVAL-001",
            "approved_by": "Synthetic human reviewer",
            "content_digest": DIGEST_A,
            "content_scope": ["interpretation.summary"],
        }
        second = decision(
            "PUB-EVT-000000000002",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            approval=approval,
            actor_type="HUMAN",
        )
        self.append(second)

        state = current_state(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(
            state["PUBDEC-aaaaaaaaaaaa"]["new_classification"],
            "APPROVED_FOR_PUBLICATION",
        )

    def test_legacy_approval_is_historical_only_not_currently_publishable(self):
        first = decision(
            "PUB-EVT-000000000026",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        approval = {
            "approval_reference": "SYNTHETIC-APPROVAL-LEGACY-001",
            "approved_by": "Synthetic human reviewer",
            "content_digest": DIGEST_A,
            "content_scope": ["interpretation.summary"],
        }
        second = decision(
            "PUB-EVT-000000000027",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            approval=approval,
            actor_type="HUMAN",
        )
        self.append(second)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(
            history[-1]["new_classification"],
            "APPROVED_FOR_PUBLICATION",
        )

        result = is_currently_publishable(
            second["event_id"],
            second["decision_id"],
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertFalse(result)

    def test_mismatched_approval_digest_is_rejected(self):
        first = decision(
            "PUB-EVT-000000000001",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)
        before = self.publication_ledger.read_bytes()

        invalid = decision(
            "PUB-EVT-000000000002",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            approval={
                "approval_reference": "SYNTHETIC-APPROVAL-002",
                "approved_by": "Synthetic human reviewer",
                "content_digest": DIGEST_B,
                "content_scope": ["interpretation.summary"],
            },
            actor_type="HUMAN",
        )

        with self.assertRaises(ValueError):
            self.append(invalid)

        self.assertEqual(self.publication_ledger.read_bytes(), before)

    def test_mismatched_approval_scope_is_rejected(self):
        first = decision(
            "PUB-EVT-000000000001",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        invalid = decision(
            "PUB-EVT-000000000002",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            approval={
                "approval_reference": "SYNTHETIC-APPROVAL-003",
                "approved_by": "Synthetic human reviewer",
                "content_digest": DIGEST_A,
                "content_scope": ["interpretation.full_record"],
            },
            actor_type="HUMAN",
        )

        with self.assertRaises(ValueError):
            self.append(invalid)

    def test_ai_cannot_grant_human_publication_approval(self):
        first = decision(
            "PUB-EVT-000000000001",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        invalid = decision(
            "PUB-EVT-000000000002",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            approval={
                "approval_reference": "SYNTHETIC-APPROVAL-004",
                "approved_by": "Synthetic reviewer",
                "content_digest": DIGEST_A,
                "content_scope": ["interpretation.summary"],
            },
            actor_type="AI",
        )

        with self.assertRaises(ValueError):
            self.append(invalid)

    def test_withdrawal_requires_prior_decision_and_preserves_history(self):
        invalid = decision(
            "PUB-EVT-000000000001",
            action="WITHDRAWAL_RECORDED",
            new_classification="WITHDRAWN",
        )
        with self.assertRaises(ValueError):
            self.append(invalid)

        first = decision("PUB-EVT-000000000001")
        self.append(first)

        withdrawal = decision(
            "PUB-EVT-000000000002",
            action="WITHDRAWAL_RECORDED",
            previous_event_id=first["event_id"],
            previous_classification="AUTO_PUBLIC",
            new_classification="WITHDRAWN",
        )
        self.append(withdrawal)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        state = current_state(
            self.publication_ledger,
            self.interpretation_ledger,
        )

        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["new_classification"], "AUTO_PUBLIC")
        self.assertEqual(history[1]["new_classification"], "WITHDRAWN")
        self.assertEqual(
            state["PUBDEC-aaaaaaaaaaaa"]["new_classification"],
            "WITHDRAWN",
        )

    def test_stale_predecessor_is_rejected_without_write(self):
        first = decision("PUB-EVT-000000000001")
        self.append(first)
        before = self.publication_ledger.read_bytes()

        invalid = decision(
            "PUB-EVT-000000000003",
            previous_event_id="PUB-EVT-ffffffffffff",
            previous_classification="AUTO_PUBLIC",
            new_classification="WITHHELD",
        )

        with self.assertRaises(ValueError):
            self.append(invalid)

        self.assertEqual(self.publication_ledger.read_bytes(), before)

    def test_interpretation_reference_must_match_real_history(self):
        invalid = decision("PUB-EVT-000000000001")
        invalid["interpretation_event_id"] = "INT-EVT-ffffffffffff"

        with self.assertRaises(ValueError):
            self.append(invalid)

        self.assertFalse(self.publication_ledger.exists())

    def test_changed_content_requires_a_new_decision(self):
        first = decision(
            "PUB-EVT-000000000001",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        changed = decision(
            "PUB-EVT-000000000002",
            action="REASSESSED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="HUMAN_REVIEW_REQUIRED",
            digest=DIGEST_B,
        )
        self.append(changed)

        state = current_state(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        latest = state["PUBDEC-aaaaaaaaaaaa"]

        self.assertEqual(latest["content_digest"], DIGEST_B)
        self.assertEqual(
            latest["new_classification"],
            "HUMAN_REVIEW_REQUIRED",
        )
        self.assertEqual(
            len(load_history(
                self.publication_ledger,
                self.interpretation_ledger,
            )),
            2,
        )


    def test_approval_cannot_change_digest_or_scope(self):
        first = decision(
            "PUB-EVT-000000000011",
            new_classification="HUMAN_REVIEW_REQUIRED",
        )
        self.append(first)

        changed_scope = ["interpretation.summary", "interpretation.reason"]
        approval = {
            "approval_reference": "synthetic-approval-1",
            "approved_by": "Synthetic reviewer",
            "content_digest": DIGEST_B,
            "content_scope": changed_scope,
        }
        approval_event = decision(
            "PUB-EVT-000000000012",
            action="APPROVAL_GRANTED",
            previous_event_id=first["event_id"],
            previous_classification="HUMAN_REVIEW_REQUIRED",
            new_classification="APPROVED_FOR_PUBLICATION",
            digest=DIGEST_B,
            scope=changed_scope,
            approval=approval,
            actor_type="HUMAN",
        )

        with self.assertRaises(ValueError):
            self.append(approval_event)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(len(history), 1)

    def test_non_approved_event_cannot_carry_approval_metadata(self):
        record = decision(
            "PUB-EVT-000000000013",
            new_classification="AUTO_PUBLIC",
            approval={
                "approval_reference": "stale-approval",
                "approved_by": "Someone",
                "content_digest": DIGEST_A,
                "content_scope": ["interpretation.summary"],
            },
        )

        with self.assertRaises(ValueError):
            self.append(record)

        self.assertEqual(
            load_history(self.publication_ledger, self.interpretation_ledger),
            [],
        )

    def test_withdrawn_decision_cannot_be_reactivated_under_same_id(self):
        first = decision("PUB-EVT-000000000014")
        self.append(first)

        withdrawal = decision(
            "PUB-EVT-000000000015",
            action="WITHDRAWAL_RECORDED",
            previous_event_id=first["event_id"],
            previous_classification="AUTO_PUBLIC",
            new_classification="WITHDRAWN",
        )
        self.append(withdrawal)

        attempted_reactivation = decision(
            "PUB-EVT-000000000016",
            action="REASSESSED",
            previous_event_id=withdrawal["event_id"],
            previous_classification="WITHDRAWN",
            new_classification="AUTO_PUBLIC",
        )

        with self.assertRaises(ValueError):
            self.append(attempted_reactivation)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(history[-1]["new_classification"], "WITHDRAWN")

    def test_stale_interpretation_reference_is_rejected(self):
        newer = interpretation_event()
        newer["event_id"] = "INT-EVT-000000000002"
        newer["timestamp"] = "2026-11-22T12:10:00Z"
        newer["action"] = "ASSESSMENT_RECORDED"
        newer["previous_event_id"] = INTERPRETATION_EVENT_ID
        newer["previous_status"] = "UNRESOLVED"
        newer["new_status"] = "SUPPORTED"
        newer["reason"] = "A second synthetic interpretation event."

        append_interpretation(newer, self.interpretation_ledger)

        stale_decision = decision("PUB-EVT-000000000017")

        with self.assertRaises(ValueError):
            self.append(stale_decision)

        self.assertEqual(
            load_history(self.publication_ledger, self.interpretation_ledger),
            [],
        )

    def test_fabricated_decision_is_not_currently_publishable(self):
        result = is_currently_publishable(
            "PUB-EVT-ffffffffffff",
            "PUBDEC-ffffffffffff",
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertFalse(result)

    def test_superseded_decision_is_not_currently_publishable(self):
        first = decision("PUB-EVT-000000000018")
        self.append(first)

        superseding = decision(
            "PUB-EVT-000000000019",
            action="REASSESSED",
            previous_event_id=first["event_id"],
            previous_classification="AUTO_PUBLIC",
            new_classification="WITHHELD",
        )
        self.append(superseding)

        result = is_currently_publishable(
            first["event_id"],
            first["decision_id"],
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertFalse(result)


    def test_competing_publication_writers_cannot_append_two_successors(self):
        first = decision("PUB-EVT-000000000020")
        self.append(first)

        barrier = Barrier(2)

        candidates = [
            decision(
                "PUB-EVT-000000000021",
                action="REASSESSED",
                previous_event_id=first["event_id"],
                previous_classification="AUTO_PUBLIC",
                new_classification="WITHHELD",
            ),
            decision(
                "PUB-EVT-000000000022",
                action="REASSESSED",
                previous_event_id=first["event_id"],
                previous_classification="AUTO_PUBLIC",
                new_classification="HUMAN_REVIEW_REQUIRED",
            ),
        ]

        def attempt(candidate):
            barrier.wait()
            try:
                self.append(candidate)
                return "APPENDED"
            except ValueError:
                return "REJECTED"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, candidates))

        self.assertEqual(results.count("APPENDED"), 1)
        self.assertEqual(results.count("REJECTED"), 1)

        history = load_history(
            self.publication_ledger,
            self.interpretation_ledger,
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["event_id"], first["event_id"])
        self.assertIn(
            history[-1]["event_id"],
            {candidate["event_id"] for candidate in candidates},
        )

    def test_malformed_publication_history_blocks_append_without_write(self):
        first = decision("PUB-EVT-000000000023")
        self.append(first)

        with self.publication_ledger.open("ab") as handle:
            handle.write(b'{"event_id": invalid-json}\n')

        before = self.publication_ledger.read_bytes()

        attempted = decision(
            "PUB-EVT-000000000024",
            action="REASSESSED",
            previous_event_id=first["event_id"],
            previous_classification="AUTO_PUBLIC",
            new_classification="WITHHELD",
        )

        with self.assertRaises(ValueError):
            self.append(attempted)

        after = self.publication_ledger.read_bytes()
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
