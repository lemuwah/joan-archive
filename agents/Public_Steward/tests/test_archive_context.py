import hashlib
import tempfile
import unittest
from pathlib import Path

from agents.Public_Steward.archive_context import build_inventory


class ArchiveContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_discovers_files_across_nested_and_hidden_directories(self):
        (self.root / "ordinary.md").write_text("Quest notes", encoding="utf-8")
        hidden = self.root / ".hidden"
        hidden.mkdir()
        (hidden / "unknown.custom").write_bytes(b"unfamiliar material")
        nested = self.root / "research" / "sources"
        nested.mkdir(parents=True)
        (nested / "record.txt").write_text("A record", encoding="utf-8")

        result = build_inventory(self.root)

        paths = [entry["path"] for entry in result["entries"]]
        self.assertEqual(
            paths,
            [".hidden/unknown.custom", "ordinary.md", "research/sources/record.txt"],
        )

    def test_records_sha256_and_file_size(self):
        content = b"Original file contents"
        path = self.root / "record.bin"
        path.write_bytes(content)

        result = build_inventory(self.root)

        entry = next(item for item in result["entries"] if item["path"] == "record.bin")
        self.assertEqual(entry["size_bytes"], len(content))
        self.assertEqual(entry["sha256"], hashlib.sha256(content).hexdigest())

    def test_inventory_order_is_deterministic(self):
        for name in ("zeta.txt", "alpha.txt", "middle.txt"):
            (self.root / name).write_text(name, encoding="utf-8")

        first = build_inventory(self.root)
        second = build_inventory(self.root)

        self.assertEqual(first["entries"], second["entries"])

    def test_inventory_does_not_modify_repository_files(self):
        path = self.root / "untouched.md"
        original = "Do not alter this file."
        path.write_text(original, encoding="utf-8")

        build_inventory(self.root)

        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertEqual(
            {item.name for item in self.root.iterdir()},
            {"untouched.md"},
        )

    def test_records_symlink_without_following_external_target(self):
        with tempfile.TemporaryDirectory() as outside:
            outside_file = Path(outside) / "private.txt"
            outside_file.write_text("Outside repository", encoding="utf-8")
            link = self.root / "outside-link"

            try:
                link.symlink_to(outside_file)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links are unavailable in this environment")

            result = build_inventory(self.root)

            entry = next(
                item for item in result["entries"]
                if item["path"] == "outside-link"
            )
            self.assertEqual(entry["kind"], "symlink")
            self.assertNotIn("Outside repository", str(result))

    def test_large_files_are_recorded_without_hashing(self):
        content = b"This file is deliberately larger than the limit."
        path = self.root / "large-record.bin"
        path.write_bytes(content)

        result = build_inventory(self.root, max_hash_bytes=8)

        entry = next(
            item for item in result["entries"]
            if item["path"] == "large-record.bin"
        )

        self.assertEqual(entry["kind"], "file")
        self.assertEqual(entry["size_bytes"], len(content))
        self.assertEqual(entry["status"], "not_hashed_size_limit")
        self.assertIsNone(entry["sha256"])

    def test_rejects_negative_hash_limit(self):
        with self.assertRaises(ValueError):
            build_inventory(self.root, max_hash_bytes=-1)

if __name__ == "__main__":
    unittest.main()
