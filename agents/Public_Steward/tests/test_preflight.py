import unittest

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.decision_engine import preflight_assessment


class PreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = build_context()

    def setUp(self):
        self.batch = {
            "batch_id": "PREFLIGHT-TEST",
            "items": [{"target_id": "TEST-1"}],
        }
        self.system = "Assess carefully."
        self.user = "A small offline test prompt."

    def run_preflight(self, **overrides):
        options = {
            "model": "explicit-test-model",
            "token_counter": lambda **kwargs: 10,
            "context_limit_tokens": 10000,
            "output_reserve_tokens": 1000,
            "safety_margin": 0.20,
        }
        options.update(overrides)
        return preflight_assessment(
            self.context,
            self.batch,
            self.system,
            self.user,
            **options,
        )

    def test_accepts_request_within_safe_budget(self):
        result = self.run_preflight()
        self.assertEqual(result["status"], "PREFLIGHT_PASSED")
        self.assertTrue(result["is_exact_token_count"])
        self.assertEqual(result["input_tokens"], 10)
        self.assertEqual(
            result["governing_documents_verified"],
            len(self.context["governing_documents"]),
)

    def test_blocks_unknown_context_limit(self):
        with self.assertRaisesRegex(ValueError, "verified positive"):
            self.run_preflight(context_limit_tokens=None)

    def test_blocks_oversized_request(self):
        with self.assertRaisesRegex(ValueError, "PREFLIGHT_BLOCKED"):
            self.run_preflight(
                context_limit_tokens=100,
                output_reserve_tokens=100,
            )

    def test_blocks_invalid_output_reserve(self):
        with self.assertRaisesRegex(ValueError, "output-token reserve"):
            self.run_preflight(output_reserve_tokens=0)

    def test_blocks_invalid_safety_margin(self):
        with self.assertRaisesRegex(ValueError, "Safety margin"):
            self.run_preflight(safety_margin=1.0)

    def test_blocks_missing_model_identifier(self):
        with self.assertRaisesRegex(ValueError, "model identifier"):
            self.run_preflight(model=" ")

    def test_blocks_changed_governing_snapshot(self):
        context = dict(self.context)
        context["governing_documents"] = [
            dict(document) for document in self.context["governing_documents"]
        ]
        context["governing_documents"][0]["sha256"] = "0" * 64

        with self.assertRaisesRegex(RuntimeError, "snapshot mismatch"):
            preflight_assessment(
                context,
                self.batch,
                self.system,
                self.user,
                model="explicit-test-model",
                token_counter=lambda **kwargs: 10,
                context_limit_tokens=10000,
            )


if __name__ == "__main__":
    unittest.main()
