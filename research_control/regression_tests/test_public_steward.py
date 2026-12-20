"""Regression tests for the read-only public steward."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO / "tools" / "public_steward.py"
SPEC = importlib.util.spec_from_file_location("public_steward", MODULE_PATH)
steward = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(steward)


class PublicStewardTests(unittest.TestCase):
    def make_root(self, page_text=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        for page in steward.PUBLIC_PAGES:
            (root / page).write_text(
                (page_text or {}).get(page, "<p>Neutral archive text.</p>\n"),
                encoding="utf-8",
            )
        return root

    def test_clean_fixture_passes_without_authority_subprocesses(self):
        root = self.make_root()
        before = {p: (root / p).read_bytes() for p in steward.PUBLIC_PAGES}
        report = steward.audit(root, run_authority_tests=False)
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["mode"], "read_only")
        self.assertEqual(
            before, {p: (root / p).read_bytes() for p in steward.PUBLIC_PAGES}
        )

    def test_identity_assignment_fails(self):
        root = self.make_root({
            "analysis.html": "<p>Anashuecot was Joan Greene.</p>\n"
        })
        report = steward.audit(root, run_authority_tests=False)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            item["rule"] == "ID-001" and item["status"] == "FAIL"
            for item in report["findings"]
        ))

    def test_possible_email_is_review_not_automatic_verdict(self):
        root = self.make_root({
            "index.html": "<p>Contact example.person@example.org</p>\n"
        })
        report = steward.audit(root, run_authority_tests=False)
        self.assertEqual(report["overall_status"], "REVIEW")
        self.assertTrue(any(
            item["rule"] == "PRIV-002" and item["status"] == "REVIEW"
            for item in report["findings"]
        ))

    def test_indigenous_context_routes_to_review(self):
        root = self.make_root({
            "analysis.html": "<p>Narragansett identity remains unresolved.</p>\n"
        })
        report = steward.audit(root, run_authority_tests=False)
        self.assertEqual(report["overall_status"], "REVIEW")
        self.assertTrue(any(
            item["rule"] == "CAREB-001"
            for item in report["findings"]
        ))

    def test_external_interpretation_marker_does_not_imply_approval(self):
        root = self.make_root({
            "analysis.html": (
                "<p>Narragansett identity remains unresolved.</p>\\n"
                "<!-- EXTERNAL INTERPRETATION -->\\n"
            )
        })

        report = steward.audit(root, run_authority_tests=False)

        self.assertTrue(any(
            item["rule"] == "CAREB-002"
            and item["status"] == "REVIEW"
            and item["path"] == "analysis.html"
            for item in report["findings"]
        ))
        self.assertIn(
            "community endorsement",
            report["interpretation"],
        )

    def test_indigenous_context_is_reported_once_per_page(self):
        root = self.make_root({
            "analysis.html": (
                "<p>Narragansett identity remains unresolved.</p>\n"
                "<p>Anashuecot appears in a colonial deed.</p>\n"
            )
        })

        report = steward.audit(root, run_authority_tests=False)
        careb_findings = [
            item for item in report["findings"]
            if item["rule"] in {"CAREB-001", "CAREB-002"}
            and item["path"].startswith("analysis.html")
        ]

        self.assertEqual(len(careb_findings), 1)
        self.assertEqual(careb_findings[0]["status"], "REVIEW")
        self.assertEqual(
            careb_findings[0]["path"],
            "analysis.html",
        )

    def test_identity_question_conflicting_with_differs_edge_is_reviewed(self):
        root = self.make_root({
            "joan-constellation.html": (
                '<p>The central question: Is Anashuecot the same person '
                'as Joan Greene?</p>\\n'
                'const links = [{source:"joan", target:"anashuecot", '
                'type:"differs"}];\\n'
            )
        })
        page = root / "joan-constellation.html"
        before = page.read_bytes()

        report = steward.audit(root, run_authority_tests=False)

        self.assertTrue(any(
            item["rule"] == "ID-002"
            and item["status"] == "REVIEW"
            and item["path"].startswith("joan-constellation.html:")
            for item in report["findings"]
        ))
        self.assertEqual(page.read_bytes(), before)
        self.assertIn('type:"differs"', page.read_text(encoding="utf-8"))

    def test_unqualified_claim_about_joans_missing_mark_is_reviewed(self):
        root = self.make_root({
            "index.html": (
                "<p>Joan did not sign or mark the deed.</p>\\n"
            )
        })

        report = steward.audit(root, run_authority_tests=False)

        self.assertTrue(any(
            item["rule"] == "FACT-001"
            and item["status"] == "REVIEW"
            and item["path"].startswith("index.html:")
            for item in report["findings"]
        ))

    def test_claim_that_joan_never_signed_the_deed_is_reviewed(self):
        root = self.make_root({
            "index.html": (
                "<p>Joan never signed the deed.</p>\\n"
            )
        })

        report = steward.audit(root, run_authority_tests=False)

        self.assertTrue(any(
            item["rule"] == "FACT-001"
            and item["status"] == "REVIEW"
            and item["path"].startswith("index.html:")
            for item in report["findings"]
        ))

    def test_qualified_missing_mark_observation_is_not_flagged(self):
        root = self.make_root({
            "index.html": (
                "<p>No mark by Joan is visible in the examined image.</p>\\n"
            )
        })

        report = steward.audit(root, run_authority_tests=False)

        self.assertFalse(any(
            item["rule"] == "FACT-001"
            and item["path"].startswith("index.html:")
            for item in report["findings"]
        ))

    def test_missing_public_page_fails(self):
        root = self.make_root()
        (root / "index.html").unlink()
        report = steward.audit(root, run_authority_tests=False)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            item["rule"] == "PUB-001"
            for item in report["findings"]
        ))

    def test_pass_does_not_claim_historical_or_community_approval(self):
        root = self.make_root()
        report = steward.audit(root, run_authority_tests=False)
        self.assertIn("does not establish historical truth", report["interpretation"])
        self.assertIn("community endorsement", report["interpretation"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
