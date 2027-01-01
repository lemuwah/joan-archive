import unittest

from agents.Public_Steward.interpretation_bridge import build_bridge_report


def synthetic_event(
    event_id,
    interpretation_id="INT-aaaaaaaaaaaa",
    wording="A synthetic interpretation.",
    supporting=None,
    contradicting=None,
):
    return {
        "event_id": event_id,
        "interpretation_id": interpretation_id,
        "timestamp": "2026-11-22T12:00:00Z",
        "action": "ASSESSMENT_RECORDED",
        "previous_event_id": "",
        "previous_status": "NONE",
        "new_status": "UNRESOLVED",
        "interpretation": wording,
        "reason": "Synthetic test only; not historical evidence.",
        "supporting_basis": supporting or [],
        "contradicting_basis": contradicting or [],
        "alternative_interpretations": ["Another synthetic possibility."],
        "uncertainty": ["The test establishes no historical fact."],
        "claim_refs": [],
        "evidence_refs": [],
        "source_refs": [],
        "next_test": "Inspect a synthetic record.",
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "bridge-test",
            "platform": "joan-archive",
            "recorded_at": "2026-11-22T12:00:00Z",
        },
    }


def synthetic_proposal(
    wording="A synthetic interpretation.",
    supporting=None,
    contradicting=None,
):
    return {
        "status": "PROPOSED_NOT_EXECUTED",
        "mode": "READ_ONLY",
        "quest_id": "SYNTHETIC-QUEST",
        "question": "Synthetic test question?",
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "proposal": {
            "sourced_context": [],
            "interpretations": [{
                "interpretation": wording,
                "assumptions": ["Synthetic assumption."],
                "alternatives": ["Another synthetic possibility."],
                "supporting_basis": supporting or [],
                "contradicting_basis": contradicting or [],
                "context_refs": ["DOC:test:synthetic.md"],
                "status": "UNRESOLVED",
            }],
        },
    }


class InterpretationBridgeTests(unittest.TestCase):

    def test_new_interpretation_remains_unlinked_without_new_id(self):
        report = build_bridge_report(synthetic_proposal(), [])

        comparison = report["comparisons"][0]

        self.assertEqual(comparison["classification"], "UNLINKED_CANDIDATE")
        self.assertIsNone(comparison["existing_interpretation_id"])
        self.assertNotIn("interpretation_id", comparison)

    def test_exact_match_finds_existing_interpretation(self):
        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                supporting=["An existing basis statement."],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(supporting=["An existing basis statement."]),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(
            comparison["classification"],
            "POSSIBLE_EXISTING_NO_CHANGE",
        )
        self.assertEqual(
            comparison["existing_interpretation_id"],
            "INT-aaaaaaaaaaaa",
        )

    def test_matching_is_case_and_whitespace_insensitive(self):
        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                wording="A synthetic interpretation.",
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(wording="  A SYNTHETIC   INTERPRETATION. "),
            history,
        )

        self.assertEqual(
            report["comparisons"][0]["classification"],
            "POSSIBLE_EXISTING_NO_CHANGE",
        )

    def test_new_basis_preserves_original_wording(self):
        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                supporting=["An existing basis statement."],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(
                supporting=[
                    "An existing basis statement.",
                    "New Evidence With Original Capitalization.",
                ]
            ),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(comparison["classification"], "POSSIBLE_REVISION")
        self.assertEqual(
            comparison["added_supporting_basis"],
            ["New Evidence With Original Capitalization."],
        )

    def test_duplicate_wording_is_reported_as_ambiguous(self):
        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                interpretation_id="INT-aaaaaaaaaaaa",
            ),
            synthetic_event(
                "INT-EVT-000000000002",
                interpretation_id="INT-bbbbbbbbbbbb",
            ),
        ]

        report = build_bridge_report(synthetic_proposal(), history)

        comparison = report["comparisons"][0]

        self.assertEqual(
            comparison["classification"],
            "AMBIGUOUS_EXACT_MATCH",
        )
        self.assertEqual(
            comparison["possible_interpretation_ids"],
            ["INT-aaaaaaaaaaaa", "INT-bbbbbbbbbbbb"],
        )
        self.assertNotIn("existing_interpretation_id", comparison)

    def test_non_proposal_input_is_rejected(self):
        proposal = synthetic_proposal()
        proposal["status"] = "EXECUTED"

        with self.assertRaisesRegex(ValueError, "unexecuted"):
            build_bridge_report(proposal, [])

    def test_bridge_report_remains_proposal_only(self):
        report = build_bridge_report(synthetic_proposal(), [])

        self.assertEqual(report["status"], "BRIDGE_PROPOSAL_ONLY")
        self.assertEqual(report["mode"], "READ_ONLY")
        self.assertEqual(report["evidence_status"], "NOT_EVIDENCE")
        self.assertFalse(report["permissions"]["load_default_ledger"])
        self.assertFalse(report["permissions"]["create_interpretation_ids"])
        self.assertFalse(report["permissions"]["append_interpretation_events"])
    def test_proposed_contradiction_matching_existing_support_is_flagged(self):
        statement = "The record identifies the property boundary."

        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                supporting=[statement],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(contradicting=[statement]),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(
            comparison["cross_category_tensions"],
            [{
                "statement": statement,
                "proposed_role": "contradicting_basis",
                "existing_role": "supporting_basis",
            }],
        )

    def test_proposed_support_matching_existing_contradiction_is_flagged(self):
        statement = "The record identifies the property boundary."

        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                contradicting=[statement],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(supporting=[statement]),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(
            comparison["cross_category_tensions"],
            [{
                "statement": statement,
                "proposed_role": "supporting_basis",
                "existing_role": "contradicting_basis",
            }],
        )
    def test_duplicate_cross_category_statements_create_one_flag(self):
        statement = "The record identifies the property boundary."

        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                supporting=[statement],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(
                contradicting=[
                    statement,
                    "  THE RECORD IDENTIFIES THE PROPERTY BOUNDARY. ",
                ]
            ),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(len(comparison["cross_category_tensions"]), 1)
        self.assertTrue(comparison["review_required"])
        self.assertEqual(
            comparison["review_flags"],
            ["CROSS_CATEGORY_TENSION"],
        )

    def test_unrelated_basis_statements_do_not_create_tension(self):
        history = [
            synthetic_event(
                "INT-EVT-000000000001",
                supporting=["The deed names a life estate."],
            )
        ]

        report = build_bridge_report(
            synthetic_proposal(
                contradicting=["The town records list another parcel."]
            ),
            history,
        )

        comparison = report["comparisons"][0]

        self.assertEqual(comparison["cross_category_tensions"], [])
        self.assertFalse(comparison["review_required"])
        self.assertEqual(comparison["review_flags"], [])
if __name__ == "__main__":
    unittest.main()
