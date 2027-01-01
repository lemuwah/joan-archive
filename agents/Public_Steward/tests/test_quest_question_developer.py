
import json
import unittest

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.quest_question_developer import (
    QUESTION_FIELDS,
    _validate_questions,
    develop_questions,
)


class FakeModel:
    def __init__(self, response=None, context_limit=1_000_000):
        self.response = response or json.dumps({
            "questions": [
                {
                    "question": "How did local recordkeeping practices shape which household relationships appear in surviving records?",
                    "why_emerged": "The workbenches discuss record creation, household relationships, and the limits of documentary visibility.",
                    "context_refs": [
                        "DOC:quest_documents:research_queue\\quests\\QUEST-JOANE-GREENE-LIFE-001\\legal_transactional_climate.md",
                        "DOC:quest_documents:research_queue\\quests\\QUEST-JOANE-GREENE-LIFE-001\\migration_mobility_diaspora.md",
                    ],
                    "alternatives": [
                        "The apparent absence may reflect record purpose rather than an absence of relationships."
                    ],
                    "discriminating_evidence": [
                        "Different record families created for different administrative purposes."
                    ],
                    "joane_connection": "NOT_YET_DEMONSTRATED",
                    "priority_rationale": "This question connects two existing lines of contextual learning without assuming a conclusion."
                }
            ],
            "unresolved_questions": [
                "Which record families survive for the relevant places and period?"
            ],
            "refusal_reason": None
        })
        self.model = "fake-question-developer"
        self.context_limit = context_limit
        self.count_calls = []
        self.create_calls = []
        self.called = False

    def get_model_context_limit(self):
        return self.context_limit

    def count_input_tokens(self, *, system, user):
        self.count_calls.append({"system": system, "user": user})
        return 100

    def create_message(self, **kwargs):
        self.called = True
        self.create_calls.append(kwargs)
        return {
            "model": self.model,
            "text": self.response,
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
        }


class QuestionDeveloperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = build_context()

    def test_develops_traceable_question_proposals(self):
        model = FakeModel()

        result = develop_questions(self.context, model)

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertEqual(result["provenance"], "AI_GENERATED_PROPOSAL")
        self.assertEqual(result["quest_id"], self.context["quest_id"])
        self.assertEqual(len(result["questions"]), 1)
        self.assertEqual(
            result["questions"][0]["joane_connection"],
            "NOT_YET_DEMONSTRATED",
        )
        self.assertTrue(model.called)
        self.assertEqual(len(model.count_calls), 1)
        self.assertEqual(len(model.create_calls), 1)

    def test_repository_launch_sequence_is_preserved_in_prompt(self):
        model = FakeModel()

        develop_questions(self.context, model)

        prompt = model.create_calls[0]["system"]

        stages = [
            "Smith's Castle/Cocumscussoc",
            "Rhode Island State Archives",
            "other local and regional repositories",
            "Brown University resources",
            "other major digital repositories",
            "open scholarly and public-domain research",
            "thematic research trails",
        ]

        positions = [prompt.index(stage) for stage in stages]

        self.assertEqual(positions, sorted(positions))
        self.assertIn("not a mandatory itinerary", prompt)
        self.assertIn("Follow valuable discoveries wherever they lead", prompt)
        self.assertIn("Never claim a search", prompt)


    def test_exact_workbench_references_are_required(self):
        response = json.loads(FakeModel().response)
        response["questions"][0]["context_refs"] = [
            "DOC:quest_documents:invented.md"
        ]

        with self.assertRaisesRegex(ValueError, "reference"):
            _validate_questions(
                json.dumps(response),
                self._material(),
            )

    def test_multiple_questions_are_preserved(self):
        response = json.loads(FakeModel().response)
        response["questions"].append({
            **response["questions"][0],
            "question": "What other records might document women's legal and household roles?",
        })

        result = _validate_questions(
            json.dumps(response),
            self._material(),
        )

        self.assertEqual(len(result["questions"]), 2)

    def test_invalid_joane_connection_status_is_rejected(self):
        response = json.loads(FakeModel().response)
        response["questions"][0]["joane_connection"] = "PROVEN"

        with self.assertRaisesRegex(ValueError, "joane_connection"):
            _validate_questions(
                json.dumps(response),
                self._material(),
            )

    def test_empty_or_invalid_model_response_is_rejected(self):
        with self.assertRaises(ValueError):
            _validate_questions("not JSON", self._material())

    def test_non_read_only_context_is_rejected_before_model_call(self):
        model = FakeModel()
        context = dict(self.context)
        context["mode"] = "WRITE"

        with self.assertRaisesRegex(ValueError, "READ_ONLY"):
            develop_questions(context, model)

        self.assertFalse(model.called)

    def test_missing_model_metadata_blocks_generation(self):
        model = FakeModel()
        model.get_model_context_limit = None

        with self.assertRaisesRegex(ValueError, "context metadata"):
            develop_questions(self.context, model)

        self.assertFalse(model.called)

    def test_oversized_request_is_blocked_before_generation(self):
        model = FakeModel(context_limit=100)

        with self.assertRaisesRegex(ValueError, "PREFLIGHT_BLOCKED"):
            develop_questions(self.context, model)

        self.assertFalse(model.called)

    def test_model_cannot_promote_proposals_to_evidence(self):
        model = FakeModel()
        original = model.create_message

        def promoted_response(**kwargs):
            result = original(**kwargs)
            result["evidence_status"] = "PROOF"
            return result

        model.create_message = promoted_response

        with self.assertRaisesRegex(ValueError, "not-evidence"):
            develop_questions(self.context, model)

    def test_model_cannot_claim_unrecognized_provenance(self):
        model = FakeModel()
        original = model.create_message

        def untrusted_response(**kwargs):
            result = original(**kwargs)
            result["provenance"] = "VERIFIED_SOURCE"
            return result

        model.create_message = untrusted_response

        with self.assertRaisesRegex(ValueError, "provenance"):
            develop_questions(self.context, model)

    def test_source_playground_is_supplied_as_research_material(self):
        model = FakeModel()

        develop_questions(self.context, model)

        self.assertEqual(len(model.create_calls), 1)
        user_payload = json.loads(model.create_calls[0]["user"])

        playground = next(
            (
                item for item in user_payload["supplied_material"]
                if item.get("path", "").replace("/", "\\").endswith(
                    "agents\\Public_Steward\\source_playground.md"
                )
            ),
            None,
        )

        self.assertIsNotNone(playground)
        self.assertTrue(playground.get("content"))
        self.assertIn(
            "Source Playground",
            playground["content"],
        )

    def test_source_playground_guides_questions_without_becoming_evidence(self):
        model = FakeModel()

        result = develop_questions(self.context, model)

        system_prompt = model.create_calls[0]["system"]

        self.assertIn("evolving documentary research", system_prompt)
        self.assertIn("repository, collection, record-series", system_prompt)
        self.assertIn("including questions", system_prompt)
        self.assertIn("not proof that a record", system_prompt)
        self.assertIn("duplicate source registry", system_prompt)
        self.assertIn("priority map of known opportunities, not a ", system_prompt)
        self.assertIn("not a fixed ranking for every question", system_prompt)
        self.assertIn("Follow valuable discoveries wherever they lead", system_prompt)
        self.assertIn("explain why it is preferable now", system_prompt)
        self.assertNotIn(
            "Follow the Source Playground's ordered research launch sequence",
            system_prompt,
        )
        self.assertEqual(result["provenance"], "AI_GENERATED_PROPOSAL")
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertFalse(result["permissions"]["write_quest_documents"])

    def _material(self):
        from agents.Public_Steward.contextualizer import _context_material
        return _context_material(self.context)


if __name__ == "__main__":
    unittest.main()
