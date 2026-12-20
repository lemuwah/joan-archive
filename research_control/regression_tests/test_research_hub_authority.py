from pathlib import Path
from html.parser import HTMLParser
import unittest


ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "research-hub.html"


class PageParser(HTMLParser):
    pass


class ResearchHubAuthorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = PAGE.read_text(encoding="utf-8")
        cls.parser = PageParser()
        cls.parser.feed(cls.page)
        cls.parser.close()

    def test_html_parses(self):
        self.assertIn("<html", self.page.lower())
        self.assertIn("</html>", self.page.lower())

    def test_page_explains_working_statuses_are_not_proof(self):
        for phrase in (
            "SUPPORTED",
            "CONTRADICTED",
            "UNRESOLVED",
            "does not mean proven or verified",
            "not a list of established historical facts",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, " ".join(self.page.split()))

    def test_page_preserves_reasoning_and_uncertainty_fields(self):
        for phrase in (
            "Supporting basis",
            "Contradicting basis",
            "Alternative interpretations",
            "Uncertainty and limitations",
            "Claim references",
            "Evidence references",
            "Source references",
            "Next test",
            "Provenance",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, " ".join(self.page.split()))

    def test_page_reads_the_interpretation_history(self):
        self.assertIn(
            "research_control/interpretation_events.jsonl", self.page
        )
        self.assertIn("interpretation_id", self.page)
        self.assertIn("new_status", self.page)

    def test_untrusted_ledger_text_is_not_inserted_as_html(self):
        self.assertIn("textContent", self.page)
        for unsafe_pattern in (
            "innerHTML",
            "document.write(",
            "eval(",
            "new Function(",
        ):
            with self.subTest(pattern=unsafe_pattern):
                self.assertNotIn(unsafe_pattern, self.page)

    def test_empty_and_error_states_are_explained(self):
        self.assertIn("No public interpretation history", self.page)
        self.assertIn("could not be loaded", self.page)
        self.assertIn("The archive has not changed", self.page)

    def test_page_does_not_claim_to_write_or_approve_findings(self):
        self.assertNotIn("method: \"POST\"", self.page)
        self.assertNotIn("method: 'POST'", self.page)
        self.assertNotIn("evidence_promotion_performed", self.page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
