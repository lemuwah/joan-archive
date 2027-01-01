import hashlib
import json
import unittest
from pathlib import Path

from agents.Public_Steward.coordinator import ROOT, build_context
from agents.Public_Steward.decision_engine import assess_batch


class FakeModel:
    def __init__(self, text, on_call=None, context_limit_tokens=1_000_000):
        self.text = text
        self.model = "fake-test-model"
        self.on_call = on_call
        self.called = False
        self.count_calls = []
        self.create_calls = []
        self.context_limit_tokens = context_limit_tokens
        self.context_limit_calls = 0

    def get_model_context_limit(self):
        self.context_limit_calls += 1
        return self.context_limit_tokens

    def count_input_tokens(self, *, system, user):
        self.count_calls.append({"system": system, "user": user})
        return 100

    def create_message(self, **kwargs):
        self.called = True
        self.create_calls.append(kwargs)
        if self.on_call:
            self.on_call()
        return {
            "model": "fake-test-model",
            "text": self.text,
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
        }


def valid_response(target_id="ST-test"):
    return json.dumps({
        "assessments": [{
            "target_id": target_id,
            "decision": "DEFER",
            "rationale": "The research question needs more context.",
            "evidence_gaps": ["Jurisdiction is unknown."],
            "risks": ["The source may be unrelated."],
            "next_step": "Identify the originating record.",
        }]
    })


class AssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = build_context()

    def setUp(self):
        self.batch = {
            "batch_id": "ASSESS-TEST",
            "items": [{
                "target_id": "ST-test",
                "target_sha256": "test-fingerprint",
                "missing_fields": ["jurisdictions"],
                "target": {
                    "target_id": "ST-test",
                    "target_type": "DOCUMENT",
                    "question": "Test research question",
                },
            }],
        }


    def test_missing_context_metadata_provider_blocks_assessment(self):
        model = FakeModel(valid_response())
        model.get_model_context_limit = None

        with self.assertRaisesRegex(ValueError, "verified model context metadata"):
            assess_batch(self.context, self.batch, model)

        self.assertEqual(model.count_calls, [])
        self.assertFalse(model.called)

    def test_invalid_context_limit_blocks_assessment(self):
        model = FakeModel(valid_response(), context_limit_tokens=0)

        with self.assertRaisesRegex(ValueError, "invalid model context limit"):
            assess_batch(self.context, self.batch, model)

        self.assertEqual(model.count_calls, [])
        self.assertFalse(model.called)

    def test_metadata_request_failure_blocks_count_and_generation(self):
        model = FakeModel(valid_response())

        def fail_metadata():
            raise RuntimeError("simulated metadata request failure")

        model.get_model_context_limit = fail_metadata

        with self.assertRaisesRegex(RuntimeError, "simulated metadata request failure"):
            assess_batch(self.context, self.batch, model)

        self.assertEqual(model.count_calls, [])
        self.assertFalse(model.called)

    def test_oversized_request_is_blocked_before_model_call(self):
        model = FakeModel(valid_response(), context_limit_tokens=100)

        with self.assertRaisesRegex(ValueError, "PREFLIGHT_BLOCKED"):
            assess_batch(self.context, self.batch, model)

        self.assertFalse(model.called)

    def test_valid_response_is_proposal_only(self):
        model = FakeModel(valid_response())

        result = assess_batch(self.context, self.batch, model)

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertEqual(result["assessments"][0]["decision"], "DEFER")
        self.assertFalse(result["permissions"]["create_targets"])
        self.assertFalse(result["permissions"]["execute_searches"])
        self.assertTrue(model.called)
        self.assertEqual(model.context_limit_calls, 1)
        self.assertEqual(len(model.count_calls), 1)
        self.assertEqual(len(model.create_calls), 1)
        self.assertEqual(
            model.count_calls[0],
            {
                "system": model.create_calls[0]["system"],
                "user": model.create_calls[0]["user"],
            },
        )
        self.assertTrue(result["preflight"]["is_exact_token_count"])
        self.assertEqual(result["preflight"]["input_tokens"], 100)

    def test_token_count_failure_blocks_generation(self):
        model = FakeModel(valid_response())

        def fail_count(**kwargs):
            raise RuntimeError("simulated token-count failure")

        model.count_input_tokens = fail_count

        with self.assertRaisesRegex(RuntimeError, "simulated token-count failure"):
            assess_batch(
                self.context,
                self.batch,
                model,
            )

        self.assertFalse(model.called)

    def test_rejects_invalid_json(self):
        model = FakeModel("not JSON")

        with self.assertRaisesRegex(ValueError, "plain JSON"):
            assess_batch(self.context, self.batch, model)

    def test_rejects_unknown_target_id(self):
        model = FakeModel(valid_response("ST-invented"))

        with self.assertRaisesRegex(ValueError, "Unknown target ID"):
            assess_batch(self.context, self.batch, model)

    def test_rejects_missing_assessment(self):
        model = FakeModel('{"assessments": []}')

        with self.assertRaisesRegex(ValueError, "omitted target"):
            assess_batch(self.context, self.batch, model)

    def test_rejects_duplicate_assessment(self):
        item = json.loads(valid_response())["assessments"][0]
        model = FakeModel(json.dumps({"assessments": [item, item]}))

        with self.assertRaisesRegex(ValueError, "Duplicate assessment"):
            assess_batch(self.context, self.batch, model)

    def test_rejects_invalid_decision(self):
        item = json.loads(valid_response())["assessments"][0]
        item["decision"] = "EXECUTE"
        model = FakeModel(json.dumps({"assessments": [item]}))

        with self.assertRaisesRegex(ValueError, "Invalid decision"):
            assess_batch(self.context, self.batch, model)

    def test_rejects_modified_snapshot_before_model_call(self):
        context = dict(self.context)
        context["governing_documents"] = [
            dict(document)
            for document in self.context["governing_documents"]
        ]
        context["governing_documents"][0]["sha256"] = "0" * 64
        model = FakeModel(valid_response())

        with self.assertRaisesRegex(RuntimeError, "changed or snapshot mismatch"):
            assess_batch(context, self.batch, model)

        self.assertFalse(model.called)

    def test_rejects_wrong_provenance(self):
        model = FakeModel(valid_response())
        original = model.create_message

        def wrong_provenance(**kwargs):
            response = original(**kwargs)
            response["evidence_status"] = "VERIFIED"
            return response

        model.create_message = wrong_provenance

        with self.assertRaisesRegex(ValueError, "not-evidence"):
            assess_batch(self.context, self.batch, model)


    def test_coordinator_context_reaches_model_intact(self):
        context = build_context(root=ROOT)
        model = FakeModel(valid_response())

        input_paths = [
            ROOT / document["path"]
            for collection in (
                context["governing_documents"],
                context["research_knowledge_documents"],
                context["reference_documents"],
                context["quest_documents"],
            )
            for document in collection
        ]
        input_paths.append(ROOT / context["event_history"]["ledger_path"])

        before = {
            path: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in input_paths
        }

        result = assess_batch(context, self.batch, model, root=ROOT)

        after = {
            path: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in input_paths
        }

        self.assertEqual(before, after)
        self.assertTrue(model.called)
        self.assertEqual(len(model.create_calls), 1)

        submitted = json.loads(model.create_calls[0]["user"])
        research_context = submitted["research_context"]

        self.assertEqual(research_context["quest_id"], context["quest_id"])

        self.assertEqual(
            research_context["governing_documents"],
            context["governing_documents"],
        )
        self.assertEqual(
            research_context["research_knowledge_documents"],
            context["research_knowledge_documents"],
        )
        self.assertEqual(
            research_context["reference_documents"],
            context["reference_documents"],
        )
        self.assertEqual(
            research_context["quest_documents"],
            context["quest_documents"],
        )
        self.assertEqual(
            research_context["event_history"],
            context["event_history"],
        )
        self.assertEqual(
            research_context["permissions"],
            context["permissions"],
        )

        self.assertEqual(
            result["governing_document_hashes"],
            [
                {"path": item["path"], "sha256": item["sha256"]}
                for item in context["governing_documents"]
            ],
        )
        self.assertEqual(
            result["research_knowledge_document_hashes"],
            [
                {"path": item["path"], "sha256": item["sha256"]}
                for item in context["research_knowledge_documents"]
            ],
        )

        self.assertEqual(result["status"], "PROPOSED_NOT_EXECUTED")
        self.assertEqual(result["mode"], "READ_ONLY")
        self.assertEqual(result["evidence_status"], "NOT_EVIDENCE")
        self.assertTrue(all(
            value is False for value in result["permissions"].values()
        ))

    def test_rejects_modified_research_knowledge_snapshot_before_model_call(self):
        context = dict(self.context)
        context["research_knowledge_documents"] = [
            dict(document)
            for document in self.context["research_knowledge_documents"]
        ]
        context["research_knowledge_documents"][0]["sha256"] = "0" * 64

        model = FakeModel(valid_response())

        with self.assertRaisesRegex(RuntimeError, "changed or snapshot mismatch"):
            assess_batch(context, self.batch, model)

        self.assertFalse(model.called)

if __name__ == "__main__":
    unittest.main()
