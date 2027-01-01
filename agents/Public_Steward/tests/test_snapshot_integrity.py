import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from agents.Public_Steward.coordinator import build_context
from agents.Public_Steward.snapshot_integrity import (
    verify_document_snapshots,
    verify_event_history_snapshot,
    verify_context_snapshots,
)


class SnapshotIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.document = self.root / "governing" / "rules.md"
        self.document.parent.mkdir()
        self.document.write_text("Original rules.", encoding="utf-8")

        digest = hashlib.sha256(b"Original rules.").hexdigest()
        self.context = {
            "governing_documents": [{
                "path": "governing/rules.md",
                "content": "Original rules.",
                "sha256": digest,
            }],
            "research_knowledge_documents": [],
            "mission_documents": [],
            "reference_documents": [],
            "quest_documents": [],
            "correction_receipts": [],
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_document_snapshot_passes(self):
        result = verify_document_snapshots(self.context, self.root)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["path"], "governing/rules.md")

    def test_modified_snapshot_content_is_rejected(self):
        context = dict(self.context)
        context["governing_documents"] = [
            dict(self.context["governing_documents"][0], content="Altered rules.")
        ]

        with self.assertRaisesRegex(RuntimeError, "snapshot mismatch"):
            verify_document_snapshots(context, self.root)

    def test_modified_live_document_is_rejected(self):
        self.document.write_text("Changed on disk.", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "changed"):
            verify_document_snapshots(self.context, self.root)

    def test_absolute_document_path_is_rejected(self):
        context = dict(self.context)
        context["governing_documents"] = [
            dict(self.context["governing_documents"][0], path=str(self.document))
        ]

        with self.assertRaisesRegex(ValueError, "relative"):
            verify_document_snapshots(context, self.root)

    def test_path_outside_repository_is_rejected(self):
        context = dict(self.context)
        context["governing_documents"] = [
            dict(self.context["governing_documents"][0], path="../outside.md")
        ]

        with self.assertRaisesRegex(ValueError, "escapes"):
            verify_document_snapshots(context, self.root)

    def test_duplicate_document_paths_are_rejected(self):
        context = dict(self.context)
        context["reference_documents"] = [
            dict(self.context["governing_documents"][0])
        ]

        with self.assertRaisesRegex(ValueError, "Duplicate snapshot path"):
            verify_document_snapshots(context, self.root)

    def test_path_aliases_to_same_file_are_rejected(self):
        context = dict(self.context)
        context["reference_documents"] = [
            dict(
                self.context["governing_documents"][0],
                path="governing/../governing/rules.md",
            )
        ]

        with self.assertRaisesRegex(ValueError, "Duplicate snapshot path"):
            verify_document_snapshots(context, self.root)

    def test_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            outside_file = Path(outside) / "outside.md"
            outside_file.write_text("Outside.", encoding="utf-8")

            link = self.root / "outside-link.md"
            try:
                link.symlink_to(outside_file)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Symlinks unavailable: {exc}")

            context = dict(self.context)
            context["governing_documents"] = [
                dict(
                    self.context["governing_documents"][0],
                    path="outside-link.md",
                )
            ]

            with self.assertRaisesRegex(ValueError, "escapes"):
                verify_document_snapshots(context, self.root)

    def test_optional_document_groups_may_be_empty(self):
        result = verify_document_snapshots(self.context, self.root)
        self.assertEqual(len(result), 1)

    def test_reference_document_is_also_verified(self):
        reference = self.root / "reference.md"
        reference.write_text("Reference.", encoding="utf-8")
        digest = hashlib.sha256(b"Reference.").hexdigest()

        context = dict(self.context)
        context["reference_documents"] = [{
            "path": "reference.md",
            "content": "Reference.",
            "sha256": digest,
        }]

        reference.write_text("Changed reference.", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "changed"):
            verify_document_snapshots(context, self.root)

    def test_valid_quest_history_passes(self):
        source_context = build_context()
        ledger_relative = source_context["event_history"]["ledger_path"]
        source_ledger = Path(__file__).resolve().parents[3] / ledger_relative

        destination = self.root / ledger_relative
        destination.parent.mkdir(parents=True)
        shutil.copyfile(source_ledger, destination)

        result = verify_event_history_snapshot(source_context, self.root)
        self.assertEqual(result["ledger_path"], ledger_relative)

    def test_changed_quest_ledger_is_rejected(self):
        source_context = build_context()
        ledger_relative = source_context["event_history"]["ledger_path"]
        source_ledger = Path(__file__).resolve().parents[3] / ledger_relative

        destination = self.root / ledger_relative
        destination.parent.mkdir(parents=True)
        shutil.copyfile(source_ledger, destination)
        destination.write_bytes(destination.read_bytes() + b"\n")

        with self.assertRaisesRegex(RuntimeError, "ledger changed"):
            verify_event_history_snapshot(source_context, self.root)

    def test_altered_supplied_event_history_is_rejected(self):
        source_context = build_context()
        ledger_relative = source_context["event_history"]["ledger_path"]
        source_ledger = Path(__file__).resolve().parents[3] / ledger_relative

        destination = self.root / ledger_relative
        destination.parent.mkdir(parents=True)
        shutil.copyfile(source_ledger, destination)

        context = dict(source_context)
        history = dict(source_context["event_history"])
        history["events"] = list(history["events"])
        history["events"][0] = dict(history["events"][0])
        history["events"][0]["event_id"] = "ALTERED"
        context["event_history"] = history

        with self.assertRaisesRegex(RuntimeError, "history changed"):
            verify_event_history_snapshot(context, self.root)

    def test_invalid_history_fingerprint_is_rejected(self):
        source_context = build_context()
        context = dict(source_context)
        history = dict(source_context["event_history"])
        history["history_sha256"] = "not-a-hash"
        context["event_history"] = history

        with self.assertRaisesRegex(ValueError, "history SHA-256"):
            verify_event_history_snapshot(context, Path(__file__).resolve().parents[3])

    def test_full_context_verification_returns_both_fingerprints(self):
        source_context = build_context()
        result = verify_context_snapshots(
            source_context,
            Path(__file__).resolve().parents[3],
        )

        self.assertIn("documents", result)
        self.assertIn("event_history", result)
        self.assertEqual(
            result["event_history"]["history_sha256"],
            source_context["event_history"]["history_sha256"],
        )

    def test_mission_document_is_verified(self):
        mission = self.root / "mission" / "first.md"
        mission.parent.mkdir()
        mission.write_text("Mission context.", encoding="utf-8")
        digest = hashlib.sha256(b"Mission context.").hexdigest()

        context = dict(self.context)
        context["mission_documents"] = [{
            "path": "mission/first.md",
            "content": "Mission context.",
            "sha256": digest,
            "role": "ACTIVE_MISSION",
        }]

        result = verify_document_snapshots(context, self.root)

        self.assertIn(
            {"path": "mission/first.md", "sha256": digest},
            result,
        )

    def test_research_knowledge_document_is_verified(self):
        research_file = self.root / "research" / "source_playground.md"
        research_file.parent.mkdir()
        research_file.write_text(
            "Historical research pathways.",
            encoding="utf-8",
        )
        digest = hashlib.sha256(
            b"Historical research pathways."
        ).hexdigest()

        context = dict(self.context)
        context["research_knowledge_documents"] = [{
            "path": "research/source_playground.md",
            "content": "Historical research pathways.",
            "sha256": digest,
        }]

        result = verify_document_snapshots(context, self.root)

        self.assertIn(
            {"path": "research/source_playground.md", "sha256": digest},
            result,
        )

        research_file.write_text(
            "Altered research pathways.",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(RuntimeError, "changed"):
            verify_document_snapshots(context, self.root)

if __name__ == "__main__":
    unittest.main()
