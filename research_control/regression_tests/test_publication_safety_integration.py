"""Temporary-ledger integration tests for publication safety."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.research_control.interpretation_events import (
    append_event as append_interpretation,
)
from tools.research_control.publication_safety_assessments import (
    append_assessment,
    calculate_content_digest,
    is_currently_safe,
    load_history,
)

INTERPRETATION_ID = "INT-aaaaaaaaaaaa"
FIRST_EVENT_ID = "INT-EVT-000000000001"
EVIDENCE_A = "EVID-000001"
EVIDENCE_B = "EVID-000002"


def make_interpretation():
    return {
        "event_id": FIRST_EVENT_ID,
        "interpretation_id": INTERPRETATION_ID,
        "timestamp": "2026-11-22T12:00:00Z",
        "action": "ASSESSMENT_RECORDED",
        "previous_event_id": "",
        "previous_status": "NONE",
        "new_status": "UNRESOLVED",
        "interpretation": "Synthetic integration-test interpretation.",
        "reason": "Synthetic test only.",
        "supporting_basis": [],
        "contradicting_basis": [],
        "alternative_interpretations": ["Synthetic alternative."],
        "uncertainty": ["Synthetic uncertainty."],
        "claim_refs": [],
        "evidence_refs": [EVIDENCE_A],
        "source_refs": [],
        "next_test": "Synthetic next test.",
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "safety-integration-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:00:00Z",
        },
    }


def make_evidence(evidence_id):
    return {
        "evidence_id": evidence_id,
        "timestamp": "2026-11-22T11:00:00Z",
        "source": {
            "title": "Synthetic test source",
            "locator": "Temporary integration fixture",
            "access_method": "DIGITAL_TEXT",
        },
        "source_status": "READ",
        "literal_observation": "Synthetic evidence only.",
        "claim_refs": [],
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "safety-integration-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T11:00:00Z",
        },
    }


class PublicationSafetyIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)

        self.safety_ledger = root / "safety.jsonl"
        self.interpretation_ledger = root / "interpretations.jsonl"
        self.evidence_ledger = root / "evidence.jsonl"

        evidence_records = [
            make_evidence(EVIDENCE_A),
            make_evidence(EVIDENCE_B),
        ]
        self.evidence_ledger.write_text(
            "".join(json.dumps(item) + "\n" for item in evidence_records),
            encoding="utf-8",
        )

        self.interpretation = make_interpretation()
        append_interpretation(
            self.interpretation,
            self.interpretation_ledger,
        )

    def tearDown(self):
        self.temp.cleanup()

    def make_assessment(
        self,
        *,
        source_ref=EVIDENCE_A,
        field_ref=EVIDENCE_A,
        outcome="HUMAN_REVIEW_REQUIRED",
    ):
        scope = ["interpretation.summary"]
        record = {
            "event_id": "PUBSAFE-EVT-000000000001",
            "assessment_id": "PUBSAFE-aaaaaaaaaaaa",
            "timestamp": "2026-11-22T12:05:00Z",
            "action": "ASSESSMENT_RECORDED",
            "previous_event_id": "",
            "previous_outcome": "NONE",
            "new_outcome": outcome,
            "interpretation_id": INTERPRETATION_ID,
            "interpretation_event_id": FIRST_EVENT_ID,
            "content_digest": "",
            "content_scope": scope,
            "source_class": "PUBLIC_RECORD",
            "rights_status": "NOT_APPLICABLE",
            "sensitivity_flags": ["NONE"],
            "field_assessments": [
                {
                    "field": "interpretation.summary",
                    "outcome": "SAFE",
                    "reason": "Synthetic test assessment.",
                    "evidence_refs": [field_ref],
                }
            ],
            "overall_reason": "Synthetic integration test.",
            "policy_version": "synthetic-test-policy-1",
            "source_refs": [source_ref],
            "rights_evidence_refs": [],
            "sensitivity_basis_refs": [],
            "provenance": {
                "actor_type": "SYSTEM",
                "actor": "safety-integration-test",
                "platform": "joan-archive",
                "recorded_at": "2026-11-22T12:05:00Z",
            },
        }
        record["content_digest"] = calculate_content_digest(
            self.interpretation, scope
        )
        return record

    def append(self, record):
        append_assessment(
            record,
            self.safety_ledger,
            self.interpretation_ledger,
            self.evidence_ledger,
        )

    def test_append_rejects_unlinked_source_evidence(self):
        record = self.make_assessment(source_ref=EVIDENCE_B)

        with self.assertRaisesRegex(ValueError, "not linked"):
            self.append(record)

        self.assertFalse(self.safety_ledger.exists())

    def test_append_rejects_unlinked_field_evidence(self):
        record = self.make_assessment(field_ref=EVIDENCE_B)

        with self.assertRaisesRegex(ValueError, "not linked"):
            self.append(record)

        self.assertFalse(self.safety_ledger.exists())

    def test_history_replay_rejects_unlinked_evidence(self):
        record = self.make_assessment(source_ref=EVIDENCE_B)
        self.safety_ledger.write_text(
            json.dumps(record) + "\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "not linked"):
            load_history(
                self.safety_ledger,
                self.interpretation_ledger,
                self.evidence_ledger,
            )

    def test_auto_safe_assessment_becomes_stale_after_interpretation_update(self):
        record = self.make_assessment(outcome="AUTO_SAFE")

        # Isolate the freshness mechanism. This mock does NOT establish
        # real publication safety or bypass the actual rights policy.
        with patch(
            "tools.research_control.publication_safety_assessments."
            "_derive_outcome",
            return_value="AUTO_SAFE",
        ):
            self.append(record)

            self.assertTrue(
                is_currently_safe(
                    record["event_id"],
                    record["assessment_id"],
                    self.safety_ledger,
                    self.interpretation_ledger,
                    self.evidence_ledger,
                )
            )

            revised = dict(self.interpretation)
            revised.update({
                "event_id": "INT-EVT-000000000002",
                "timestamp": "2026-11-22T12:10:00Z",
                "action": "ASSESSMENT_RECORDED",
                "previous_event_id": FIRST_EVENT_ID,
                "previous_status": "UNRESOLVED",
                "new_status": "SUPPORTED",
                "interpretation": "Revised synthetic interpretation.",
                "provenance": {
                    "actor_type": "SYSTEM",
                    "actor": "safety-integration-test",
                    "platform": "joan-archive",
                    "recorded_at": "2026-11-22T12:10:00Z",
                },
            })
            append_interpretation(
                revised,
                self.interpretation_ledger,
            )

            self.assertFalse(
                is_currently_safe(
                    record["event_id"],
                    record["assessment_id"],
                    self.safety_ledger,
                    self.interpretation_ledger,
                    self.evidence_ledger,
                )
            )


if __name__ == "__main__":
    unittest.main()
