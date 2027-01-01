import json
import unittest

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.research_session import run_research_session


def valid_proposal():
    return json.dumps({
        "sourced_context": [],
        "perspectives": [],
        "assumption_audit": [],
        "interpretations": [{
            "interpretation": (
                "Synthetic test interpretation: a document may have "
                "more than one useful research context."
            ),
            "assumptions": ["This is a test assumption, not a historical claim."],
            "alternatives": ["The document may have only one relevant context."],
            "supporting_basis": ["Synthetic supporting statement for pipeline testing."],
            "contradicting_basis": [],
            "status": "UNRESOLVED",
            "context_refs": ["DOC:governing_documents:AGENT_GUARDRAILS.md"],
        }],
        "record_location_hypotheses": [],
        "next_tests": [],
        "unresolved_questions": [
            "Which contemporary records might answer this question?"
        ],
        "refusal_reason": None,
    })


class FakeModel:
    def __init__(self):
        self.model = "fake-research-session-model"
        self.called = False

    def get_model_context_limit(self):
        return 1_000_000

    def count_input_tokens(self, *, system, user):
        return 100

    def create_message(self, **kwargs):
        self.called = True
        return {
            "model": self.model,
            "text": valid_proposal(),
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
        }


class ResearchSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = build_context()

    def test_session_connects_contextualizer_and_bridge(self):
        model = FakeModel()

        result = run_research_session(
            self.context,
            "What historical records could help us understand Joane's world?",
            model,
            [],
        )

        self.assertTrue(model.called)
        self.assertEqual(result["status"], "RESEARCH_SESSION_PROPOSAL_ONLY")
        self.assertEqual(
            result["contextualizer_result"]["status"],
            "PROPOSED_NOT_EXECUTED",
        )
        self.assertEqual(
            result["interpretation_report"]["status"],
            "BRIDGE_PROPOSAL_ONLY",
        )
        self.assertEqual(
            result["interpretation_report"]["history_event_count"],
            0,
        )
        comparisons = result["interpretation_report"]["comparisons"]
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(
            comparisons[0]["classification"],
            "UNLINKED_CANDIDATE",
        )
        self.assertEqual(
            comparisons[0]["interpretation"],
            "Synthetic test interpretation: a document may have "
            "more than one useful research context.",
        )
        self.assertFalse(result["permissions"]["load_default_ledger"])
        self.assertFalse(result["permissions"]["append_interpretation_events"])
        self.assertFalse(result["permissions"]["alter_evidence"])

    def test_invalid_history_is_rejected_before_model_call(self):
        model = FakeModel()

        with self.assertRaises(ValueError):
            run_research_session(
                self.context,
                "Test question",
                model,
                [{}],
            )

        self.assertFalse(model.called)

    def test_history_must_be_explicitly_supplied_as_a_list(self):
        model = FakeModel()

        with self.assertRaisesRegex(ValueError, "explicitly supplied list"):
            run_research_session(
                self.context,
                "Test question",
                model,
                None,
            )

        self.assertFalse(model.called)


if __name__ == "__main__":
    unittest.main()
