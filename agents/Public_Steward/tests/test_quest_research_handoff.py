
import unittest
from unittest.mock import patch

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.snapshot_integrity import IntegrityViolation
from agents.Public_Steward.quest_research_handoff import (
    run_research_handoff,
)


def question(text, connection="NOT_YET_DEMONSTRATED"):
    return {
        "question": text,
        "why_emerged": "This question emerged from connected Quest workbenches.",
        "context_refs": [
            "DOC:quest_documents:research_queue\\quests\\QUEST-JOANE-GREENE-LIFE-001\\learning.md"
        ],
        "alternatives": ["More than one explanation remains possible."],
        "discriminating_evidence": ["Compare relevant record families."],
        "joane_connection": connection,
        "priority_rationale": "This is a useful documentary trail to investigate.",
    }


def question_result(questions=None, refusal=None):
    return {
        "status": "PROPOSED_NOT_EXECUTED",
        "mode": "READ_ONLY",
        "quest_id": "QUEST-JOANE-GREENE-LIFE-001",
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "questions": questions or [],
        "unresolved_questions": ["An original question remains unresolved."],
        "refusal_reason": refusal,
        "permissions": {
            "write_quest_documents": False,
            "create_or_enroll_targets": False,
            "execute_searches": False,
            "alter_evidence": False,
            "promote_claims": False,
            "external_actions": False,
        },
    }


def contextualization_result(question_text, unresolved=None):
    return {
        "status": "PROPOSED_NOT_EXECUTED",
        "mode": "READ_ONLY",
        "quest_id": "QUEST-JOANE-GREENE-LIFE-001",
        "question": question_text,
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "proposal": {
            "unresolved_questions": unresolved or [],
            "interpretations": [],
            "perspectives": [],
            "assumption_audit": [],
            "record_location_hypotheses": [],
            "next_tests": [],
            "sourced_context": [],
            "refusal_reason": None,
        },
        "permissions": {
            "write_quest_documents": False,
            "create_or_enroll_targets": False,
            "execute_searches": False,
            "alter_evidence": False,
            "promote_claims": False,
            "external_actions": False,
        },
    }


class QuestResearchHandoffTests(unittest.TestCase):

    def setUp(self):
        self.context = build_context()

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_contextualizes_every_question_independently(
        self, develop_mock, contextualize_mock
    ):
        questions = [
            question("How did local recordkeeping shape surviving records?"),
            question("What other records might reveal household relationships?"),
        ]
        develop_mock.return_value = question_result(questions)
        contextualize_mock.side_effect = lambda context, text, model, root=None: (
            contextualization_result(text)
        )

        result = run_research_handoff(self.context, object())

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["summary"]["questions_proposed"], 2)
        self.assertEqual(result["summary"]["contextualized"], 2)
        self.assertEqual(result["summary"]["failed"], 0)
        self.assertEqual(len(result["question_results"]), 2)
        self.assertEqual(contextualize_mock.call_count, 2)

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_one_failure_does_not_erase_other_questions(
        self, develop_mock, contextualize_mock
    ):
        questions = [
            question("First research trail"),
            question("Second research trail"),
            question("Third research trail"),
        ]
        develop_mock.return_value = question_result(questions)

        def contextualize_side_effect(context, text, model, root=None):
            if text == "Second research trail":
                raise RuntimeError("Temporary contextualization failure.")
            return contextualization_result(text)

        contextualize_mock.side_effect = contextualize_side_effect

        result = run_research_handoff(self.context, object())

        self.assertEqual(result["status"], "PARTIALLY_CONTEXTUALIZED")
        self.assertEqual(result["summary"]["questions_proposed"], 3)
        self.assertEqual(result["summary"]["contextualized"], 2)
        self.assertEqual(result["summary"]["failed"], 1)
        self.assertEqual(len(result["question_results"]), 3)
        self.assertEqual(
            result["question_results"][1]["status"],
            "CONTEXTUALIZATION_FAILED",
        )
        self.assertEqual(
            result["question_results"][1]["question"]["question"],
            "Second research trail",
        )
        self.assertEqual(
            result["question_results"][2]["status"],
            "CONTEXTUALIZED",
        )

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_empty_question_list_stops_without_inventing_questions(
        self, develop_mock, contextualize_mock
    ):
        develop_mock.return_value = question_result()

        result = run_research_handoff(self.context, object())

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["question_results"], [])
        contextualize_mock.assert_not_called()

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_refusal_is_preserved_without_contextualization(
        self, develop_mock, contextualize_mock
    ):
        develop_mock.return_value = question_result(
            refusal="The supplied material does not support a responsible new question."
        )

        result = run_research_handoff(self.context, object())

        self.assertEqual(
            result["refusal_reason"],
            "The supplied material does not support a responsible new question.",
        )
        self.assertEqual(result["question_results"], [])
        contextualize_mock.assert_not_called()

    def test_non_read_only_context_is_rejected(self):
        context = dict(self.context)
        context["mode"] = "WRITE"

        with self.assertRaisesRegex(ValueError, "READ_ONLY"):
            run_research_handoff(context, object())

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_question_evidence_promotion_is_rejected(
        self, develop_mock, contextualize_mock
    ):
        invalid = question_result([question("A research question")])
        invalid["evidence_status"] = "PROOF"
        develop_mock.return_value = invalid

        with self.assertRaisesRegex(ValueError, "NOT_EVIDENCE"):
            run_research_handoff(self.context, object())

        contextualize_mock.assert_not_called()

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_contextualization_evidence_promotion_is_rejected(
        self, develop_mock, contextualize_mock
    ):
        develop_mock.return_value = question_result(
            [question("A research question")]
        )
        invalid = contextualization_result("A research question")
        invalid["evidence_status"] = "PROOF"
        contextualize_mock.return_value = invalid

        result = run_research_handoff(self.context, object())

        self.assertEqual(
            result["status"],
            "CONTEXTUALIZATION_FAILED",
        )
        self.assertEqual(result["summary"]["failed"], 1)
        self.assertEqual(
            result["question_results"][0]["status"],
            "CONTEXTUALIZATION_FAILED",
        )

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_unresolved_questions_are_preserved_and_deduplicated(
        self, develop_mock, contextualize_mock
    ):
        develop_mock.return_value = question_result(
            [question("A research question")]
        )
        contextualize_mock.return_value = contextualization_result(
            "A research question",
            unresolved=[
                "An original question remains unresolved.",
                "A new contextual question remains unresolved.",
            ],
        )

        result = run_research_handoff(self.context, object())

        self.assertEqual(
            result["unresolved_questions"],
            [
                "An original question remains unresolved.",
                "A new contextual question remains unresolved.",
            ],
        )

    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_permissions_remain_read_only(
        self, develop_mock, contextualize_mock
    ):
        develop_mock.return_value = question_result(
            [question("A research question")]
        )
        contextualize_mock.return_value = contextualization_result(
            "A research question"
        )

        result = run_research_handoff(self.context, object())

        self.assertTrue(
            all(value is False for value in result["permissions"].values())
        )


    @patch("agents.Public_Steward.quest_research_handoff.contextualize")
    @patch("agents.Public_Steward.quest_research_handoff.develop_questions")
    def test_integrity_violation_stops_all_remaining_questions(
        self, develop_mock, contextualize_mock
    ):
        questions = [
            question("First research trail"),
            question("Second research trail"),
            question("Third research trail"),
        ]
        develop_mock.return_value = question_result(questions)

        def contextualize_side_effect(context, text, model, root=None):
            if text == "Second research trail":
                raise IntegrityViolation("Protected snapshot changed.")
            return contextualization_result(text)

        contextualize_mock.side_effect = contextualize_side_effect

        with self.assertRaisesRegex(
            IntegrityViolation, "Protected snapshot changed"
        ):
            run_research_handoff(self.context, object())

        self.assertEqual(contextualize_mock.call_count, 2)
        self.assertEqual(
            contextualize_mock.call_args_list[0].args[1],
            "First research trail",
        )
        self.assertEqual(
            contextualize_mock.call_args_list[1].args[1],
            "Second research trail",
        )


if __name__ == "__main__":
    unittest.main()
