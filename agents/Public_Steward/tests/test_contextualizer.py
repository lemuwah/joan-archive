import json
import unittest
from unittest.mock import patch

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.contextualizer import (
    RESPONSE_FIELDS,
    _validate_response,
    _context_material,
    contextualize,
)


def valid_proposal():
    return json.dumps({
        "sourced_context": [],
        "perspectives": [],
        "assumption_audit": [],
        "interpretations": [],
        "record_location_hypotheses": [],
        "next_tests": [],
        "unresolved_questions": [
            "Which contemporary records might answer this question?"
        ],
        "refusal_reason": "The supplied material is insufficient for a historical interpretation.",
    })


class FakeModel:
    def __init__(self, response=None, on_call=None, context_limit=1_000_000):
        self.response = response if response is not None else valid_proposal()
        self.on_call = on_call
        self.model = "fake-contextualizer"
        self.context_limit = context_limit
        self.called = False
        self.count_calls = []
        self.create_calls = []

    def get_model_context_limit(self):
        return self.context_limit

    def count_input_tokens(self, *, system, user):
        self.count_calls.append({"system": system, "user": user})
        return 100

    def create_message(self, **kwargs):
        self.called = True
        self.create_calls.append(kwargs)
        if self.on_call:
            self.on_call()
        return {
            "model": self.model,
            "text": self.response,
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
        }


class ContextualizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = build_context()

    def test_event_history_material_has_matching_fingerprint(self):
        material = _context_material(self.context)
        history = self.context["event_history"]

        history_material = next(
            item for item in material
            if item["path"] == history["ledger_path"]
        )

        self.assertEqual(
            history_material["sha256"],
            history["history_sha256"],
        )
        self.assertIsInstance(history_material["content"], str)
        self.assertTrue(history_material["content"])

    def test_event_history_mutation_during_generation_is_rejected(self):
        context = build_context()

        def mutate_history():
            context["event_history"]["events"][0]["event_id"] = "ALTERED"

        model = FakeModel(on_call=mutate_history)

        with self.assertRaisesRegex(RuntimeError, "Quest event history changed"):
            contextualize(context, "Test question", model)

        self.assertTrue(model.called)

    def test_valid_response_is_proposal_only(self):
        model = FakeModel()

        result = contextualize(
            self.context,
            "What historical systems shaped life around Quidnessett?",
            model,
        )

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertEqual(result["provenance"], "AI_GENERATED_PROPOSAL")
        self.assertEqual(
            set(result["proposal"]),
            RESPONSE_FIELDS,
        )
        self.assertFalse(result["permissions"]["write_quest_documents"])
        self.assertFalse(result["permissions"]["execute_searches"])
        self.assertFalse(result["permissions"]["promote_claims"])
        self.assertTrue(model.called)
        self.assertEqual(len(model.count_calls), 1)
        self.assertEqual(len(model.create_calls), 1)
        self.assertEqual(
            model.count_calls[0],
            {
                "system": model.create_calls[0]["system"],
                "user": model.create_calls[0]["user"],
            },
        )

    def test_empty_question_is_rejected_before_model_call(self):
        model = FakeModel()

        with self.assertRaisesRegex(ValueError, "specific research question"):
            contextualize(self.context, "  ", model)

        self.assertFalse(model.called)

    def test_non_read_only_context_is_rejected(self):
        model = FakeModel()
        context = dict(self.context)
        context["mode"] = "WRITE"

        with self.assertRaisesRegex(ValueError, "READ_ONLY"):
            contextualize(context, "Test question", model)

        self.assertFalse(model.called)

    def test_missing_model_metadata_blocks_generation(self):
        model = FakeModel()
        model.get_model_context_limit = None

        with self.assertRaisesRegex(ValueError, "verified model context metadata"):
            contextualize(self.context, "Test question", model)

        self.assertEqual(model.count_calls, [])
        self.assertFalse(model.called)

    def test_oversized_request_is_blocked_before_generation(self):
        model = FakeModel(context_limit=100)

        with self.assertRaisesRegex(ValueError, "PREFLIGHT_BLOCKED"):
            contextualize(self.context, "Test question", model)

        self.assertFalse(model.called)

    def test_invalid_json_is_rejected(self):
        model = FakeModel("not JSON")

        with self.assertRaisesRegex(ValueError, "plain JSON"):
            contextualize(self.context, "Test question", model)

    def test_unrecognized_response_provenance_is_rejected(self):
        model = FakeModel()
        original = model.create_message

        def untrusted_response(**kwargs):
            result = original(**kwargs)
            result["provenance"] = "VERIFIED_SOURCE"
            return result

        model.create_message = untrusted_response

        with self.assertRaisesRegex(ValueError, "provenance"):
            contextualize(self.context, "Test question", model)

    def test_evidence_promotion_response_is_rejected(self):
        model = FakeModel()
        original = model.create_message

        def promoted_response(**kwargs):
            result = original(**kwargs)
            result["evidence_status"] = "PROOF"
            return result

        model.create_message = promoted_response

        with self.assertRaisesRegex(ValueError, "not-evidence"):
            contextualize(self.context, "Test question", model)

    def test_historical_source_citations_are_unavailable(self):
        proposal = json.loads(valid_proposal())
        proposal["sourced_context"] = [{
            "statement": "A purported historical fact.",
            "source_refs": ["A source that was never supplied."],
            "limitations": ["Not independently verified."],
        }]

        material = [{
            "ref_id": "DOC:quest_documents:notes.md",
            "ref_type": "document",
            "group": "quest_documents",
            "path": "notes.md",
            "content": "Supplied research notes only.",
            "sha256": "test",
        }]

        with self.assertRaisesRegex(
            ValueError, "Historical source citations are unavailable"
        ):
            _validate_response(json.dumps(proposal), material)

    def test_exact_document_reference_is_accepted(self):
        proposal = json.loads(valid_proposal())
        proposal["perspectives"] = [{
            "lens": "RECORD_CREATOR",
            "question": "Who created the record?",
            "standpoint": "The record creator's administrative purpose.",
            "alternatives": [],
            "context_refs": ["DOC:quest_documents:notes.md"],
        }]

        material = [{
            "ref_id": "DOC:quest_documents:notes.md",
            "ref_type": "document",
            "group": "quest_documents",
            "path": "notes.md",
            "content": "Research notes.",
            "sha256": "test",
        }]

        result = _validate_response(json.dumps(proposal), material)
        self.assertEqual(
            result["perspectives"][0]["context_refs"],
            ["DOC:quest_documents:notes.md"],
        )

    def test_exact_quest_event_reference_is_accepted(self):
        proposal = json.loads(valid_proposal())
        proposal["next_tests"] = [{
            "question": "What record could test this lead?",
            "purpose": "Identify a discriminating record.",
            "discriminating_results": ["A matching record or a scoped negative search."],
            "context_refs": ["EVENT:QEV-000004"],
        }]

        material = [{
            "ref_id": "EVENT_HISTORY",
            "ref_type": "event_history",
            "path": "events.jsonl",
            "content": "[]",
            "sha256": "test",
            "events": [{"event_id": "QEV-000004"}],
        }]

        result = _validate_response(json.dumps(proposal), material)
        self.assertEqual(
            result["next_tests"][0]["context_refs"],
            ["EVENT:QEV-000004"],
        )

    def test_invented_document_reference_is_rejected(self):
        proposal = json.loads(valid_proposal())
        proposal["interpretations"] = [{
            "interpretation": "A possible explanation.",
            "assumptions": [],
            "alternatives": [],
            "supporting_basis": [],
            "contradicting_basis": [],
            "status": "PROPOSED",
            "context_refs": ["DOC:quest_documents:missing.md"],
        }]

        material = [{
            "ref_id": "DOC:quest_documents:notes.md",
            "ref_type": "document",
            "group": "quest_documents",
            "path": "notes.md",
            "content": "Research notes.",
            "sha256": "test",
        }]

        with self.assertRaisesRegex(ValueError, "Context reference not found"):
            _validate_response(json.dumps(proposal), material)

    def test_document_path_fragment_is_rejected(self):
        proposal = json.loads(valid_proposal())
        proposal["perspectives"] = [{
            "lens": "RECORD_CREATOR",
            "question": "Who created the record?",
            "standpoint": "Administrative context.",
            "alternatives": [],
            "context_refs": ["notes.md"],
        }]

        material = [{
            "ref_id": "DOC:quest_documents:notes.md",
            "ref_type": "document",
            "group": "quest_documents",
            "path": "notes.md",
            "content": "Research notes.",
            "sha256": "test",
        }]

        with self.assertRaisesRegex(ValueError, "Context reference not found"):
            _validate_response(json.dumps(proposal), material)

    def test_invented_quest_event_id_is_rejected(self):
        proposal = json.loads(valid_proposal())
        proposal["next_tests"] = [{
            "question": "What should be searched?",
            "purpose": "Test a lead.",
            "discriminating_results": ["A result that distinguishes alternatives."],
            "context_refs": ["EVENT:QEV-999999"],
        }]

        material = [{
            "ref_id": "EVENT_HISTORY",
            "ref_type": "event_history",
            "path": "events.jsonl",
            "content": "[]",
            "sha256": "test",
            "events": [{"event_id": "QEV-000004"}],
        }]

        with self.assertRaisesRegex(ValueError, "Context reference not found"):
            _validate_response(json.dumps(proposal), material)

    def test_empty_context_references_are_accepted(self):
        proposal = json.loads(valid_proposal())
        material = [{
            "ref_id": "DOC:quest_documents:notes.md",
            "ref_type": "document",
            "group": "quest_documents",
            "path": "notes.md",
            "content": "Research notes.",
            "sha256": "test",
        }]

        result = _validate_response(json.dumps(proposal), material)
        self.assertEqual(result["perspectives"], [])
        self.assertEqual(result["sourced_context"], [])

    def test_contract_change_during_run_blocks_result(self):
        model = FakeModel()

        with patch(
            "agents.Public_Steward.contextualizer._verify_contract",
            side_effect=RuntimeError("Contextualizer contract changed during the run."),
        ):
            with self.assertRaisesRegex(RuntimeError, "contract changed"):
                contextualize(self.context, "Test question", model)

        self.assertTrue(model.called)

    def test_unexpected_response_fields_are_rejected(self):
        proposal = json.loads(valid_proposal())
        proposal["invented_claims"] = []

        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            _validate_response(json.dumps(proposal), [])

    def test_non_object_perspective_is_rejected(self):
        proposal = json.loads(valid_proposal())
        proposal["perspectives"] = ["A perspective"]

        with self.assertRaisesRegex(ValueError, "entry must be an object"):
            _validate_response(json.dumps(proposal), [])

    def test_mission_documents_reach_contextualizer_with_role(self):
        material = _context_material(self.context)

        mission_documents = [
            item for item in material
            if item.get("group") == "mission_documents"
        ]

        self.assertEqual(
            len(mission_documents),
            len(self.context["mission_documents"]),
        )

        for supplied, original in zip(
            mission_documents,
            self.context["mission_documents"],
        ):
            self.assertEqual(
                supplied["ref_id"],
                f"DOC:mission_documents:{original['path']}",
            )
            self.assertEqual(supplied["content"], original["content"])
            self.assertEqual(supplied["sha256"], original["sha256"])
            self.assertEqual(supplied["role"], original["role"])

    def test_research_knowledge_documents_reach_contextualizer(self):
        material = _context_material(self.context)

        research_documents = [
            item for item in material
            if item.get("group") == "research_knowledge_documents"
        ]

        self.assertEqual(
            len(research_documents),
            len(self.context["research_knowledge_documents"]),
        )

        for supplied, original in zip(
            research_documents,
            self.context["research_knowledge_documents"],
        ):
            self.assertEqual(
                supplied["ref_id"],
                f"DOC:research_knowledge_documents:{original['path']}",
            )
            self.assertEqual(
                supplied["group"],
                "research_knowledge_documents",
            )
            self.assertEqual(supplied["content"], original["content"])
            self.assertEqual(supplied["sha256"], original["sha256"])

if __name__ == "__main__":
    unittest.main()
