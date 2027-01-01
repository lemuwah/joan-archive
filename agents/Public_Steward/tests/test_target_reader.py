import tempfile
import unittest
from pathlib import Path

from tools.research_control.search_targets import read_targets


class TargetReaderTests(unittest.TestCase):
    def test_reads_valid_registry_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.yml"
            original = (
                "targets:\n"
                "- target_id: ST-test001\n"
                "  question: Test question\n"
                "  status: READY_SHADOW\n"
            )
            path.write_text(original, encoding="utf-8")

            targets = read_targets(path)

            self.assertEqual(len(targets), 1)
            self.assertEqual(targets[0]["target_id"], "ST-test001")
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_rejects_duplicate_target_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.yml"
            path.write_text(
                "targets:\n"
                "- target_id: ST-duplicate\n"
                "- target_id: ST-duplicate\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Duplicate target_id"):
                read_targets(path)

    def test_rejects_missing_target_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.yml"
            path.write_text("targets:\n- question: Missing ID\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "target_id"):
                read_targets(path)

    def test_rejects_invalid_yaml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.yml"
            path.write_text("targets: [\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "YAML"):
                read_targets(path)

    def test_rejects_wrong_registry_structure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.yml"
            path.write_text("items: []\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "targets list"):
                read_targets(path)

    def test_rejects_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.yml"

            with self.assertRaises(FileNotFoundError):
                read_targets(path)


if __name__ == "__main__":
    unittest.main()
