import unittest

from agents.Public_Steward.decision_engine import build_batch_plan


class BatchPlannerTests(unittest.TestCase):
    def test_all_document_targets_are_batched(self):
        targets = [
            {"target_id": f"ST-{number:03}", "target_type": "DOCUMENT"}
            for number in range(53)
        ]

        plan = build_batch_plan(targets, batch_size=25)

        self.assertEqual(plan["research_target_count"], 53)
        self.assertEqual(plan["assessed_target_count"], 53)
        self.assertEqual(
            [len(batch["items"]) for batch in plan["batches"]],
            [25, 25, 3],
        )

    def test_order_is_deterministic(self):
        targets = [
            {"target_id": "ST-z", "target_type": "DOCUMENT"},
            {"target_id": "ST-a", "target_type": "DOCUMENT"},
        ]

        first = build_batch_plan(targets)
        second = build_batch_plan(list(reversed(targets)))

        first_ids = [
            item["target_id"]
            for batch in first["batches"]
            for item in batch["items"]
        ]
        second_ids = [
            item["target_id"]
            for batch in second["batches"]
            for item in batch["items"]
        ]
        self.assertEqual(first_ids, second_ids)
        self.assertEqual(first_ids, ["ST-a", "ST-z"])

    def test_system_test_is_isolated(self):
        targets = [
            {"target_id": "ST-doc", "target_type": "DOCUMENT"},
            {"target_id": "ST-test", "target_type": "SYSTEM_TEST"},
        ]

        plan = build_batch_plan(targets)

        self.assertEqual(plan["assessed_target_count"], 1)
        self.assertEqual(plan["control_targets"], ["ST-test"])

    def test_unknown_type_is_quarantined(self):
        targets = [
            {"target_id": "ST-unknown", "target_type": "SURPRISE"}
        ]

        plan = build_batch_plan(targets)

        self.assertEqual(plan["assessed_target_count"], 0)
        self.assertEqual(plan["quarantined_target_count"], 1)

    def test_missing_fields_are_flagged_not_filled(self):
        target = {
            "target_id": "ST-incomplete",
            "target_type": "DOCUMENT",
            "question": "Test question",
        }

        plan = build_batch_plan([target])
        item = plan["batches"][0]["items"][0]

        self.assertIn("jurisdictions", item["missing_fields"])
        self.assertEqual(item["target"], target)

    def test_duplicate_ids_are_rejected(self):
        targets = [
            {"target_id": "ST-same", "target_type": "DOCUMENT"},
            {"target_id": "ST-same", "target_type": "DOCUMENT"},
        ]

        with self.assertRaisesRegex(ValueError, "Duplicate target_id"):
            build_batch_plan(targets)

    def test_invalid_batch_size_is_rejected(self):
        with self.assertRaises(ValueError):
            build_batch_plan([], batch_size=0)


if __name__ == "__main__":
    unittest.main()
