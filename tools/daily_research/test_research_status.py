"""Regression tests for catalog-level daily research status tracking."""

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import sweep


class ResearchStatusTests(unittest.TestCase):
    def test_source_status_classification(self):
        cases = [
            ({"results": [{"title": "A"}]}, "FOUND"),
            ({"results": [], "error": "timeout"}, "ERROR"),
            ({"results": []}, "NO_RESULTS"),
        ]
        for record, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(sweep.source_result_status(record), expected)

    def test_aggregate_status_classification(self):
        cases = [
            (
                {
                    "ia": {"status": "FOUND"},
                    "loc": {"status": "FOUND"},
                },
                "FOUND",
            ),
            (
                {
                    "ia": {"status": "FOUND"},
                    "loc": {"status": "ERROR"},
                },
                "PARTIAL",
            ),
            (
                {
                    "ia": {"status": "NO_RESULTS"},
                    "loc": {"status": "NO_RESULTS"},
                },
                "NO_RESULTS",
            ),
            (
                {
                    "ia": {"status": "ERROR"},
                    "loc": {"status": "NO_RESULTS"},
                },
                "ERROR",
            ),
        ]
        for sources, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(
                    sweep.aggregate_query_status(sources), expected
                )

    def test_run_preserves_partial_catalog_failure(self):
        people = [{
            "name": "John Greene of Quidnessett",
            "page": "test-person.md",
            "text": "# John Greene of Quidnessett\n",
        }]

        def successful_ia(session, query, rows):
            return [{
                "source": "internet_archive",
                "title": "Controlled test result",
            }]

        def failed_loc(session, query, rows):
            raise RuntimeError("Controlled test failure")

        with tempfile.TemporaryDirectory() as temp_dir:
            args = Namespace(
                date="2099-01-01",
                output=temp_dir,
                rows=1,
                delay=0,
                max_queries=1,
                dry_run=False,
            )

            with (
                patch.object(sweep, "person_names", return_value=people),
                patch.object(sweep, "ia_search", side_effect=successful_ia),
                patch.object(sweep, "loc_search", side_effect=failed_loc),
                patch.object(sweep.time, "sleep"),
            ):
                result_path, summary_path = sweep.run(args)

            record = json.loads(result_path.read_text().splitlines()[0])
            summary = json.loads(summary_path.read_text())

        self.assertEqual(record["status"], "PARTIAL")
        self.assertEqual(
            record["source_results"]["internet_archive"]["status"], "FOUND"
        )
        self.assertEqual(
            record["source_results"]["library_of_congress"]["status"], "ERROR"
        )
        self.assertEqual(len(record["results"]), 1)
        self.assertEqual(len(record["errors"]), 1)
        self.assertEqual(summary["partial_queries"], 1)
        self.assertEqual(summary["found_queries"], 0)
        self.assertEqual(summary["error_queries"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
