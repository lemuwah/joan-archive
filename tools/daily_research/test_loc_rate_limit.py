"""Regression tests for LOC rate-limit handling in the daily sweep."""

import json
import tempfile
import unittest
from argparse import Namespace
from types import SimpleNamespace
from unittest.mock import patch

import requests
import sweep


class LocRateLimitTests(unittest.TestCase):
    def test_loc_429_stops_later_loc_calls_without_losing_other_results(self):
        people = [{
            "name": "John Greene of Quidnessett",
            "page": "test-person.md",
            "text": "# John Greene of Quidnessett\n",
        }]
        atom = SimpleNamespace(
            value="John Greene",
            field="name",
            status="TEST_ONLY",
        )

        response = requests.Response()
        response.status_code = 429
        response.headers["Retry-After"] = "60"
        rate_limit_error = requests.HTTPError(
            "429 Too Many Requests",
            response=response,
        )

        loc_calls = []

        def loc_rate_limited(session, query, rows):
            loc_calls.append(query)
            raise rate_limit_error

        def ia_result(session, query, rows):
            return [{
                "source": "internet_archive",
                "record_id": "controlled-test-record",
                "title": "Controlled test result",
            }]

        with tempfile.TemporaryDirectory() as directory:
            args = Namespace(
                date="2099-01-02",
                output=directory,
                rows=1,
                delay=0,
                max_queries=2,
                dry_run=False,
            )

            with (
                patch.object(sweep, "person_names", return_value=people),
                patch.object(
                    sweep, "discovery_name_atoms", return_value=[atom]
                ),
                patch.object(sweep, "ia_search", side_effect=ia_result),
                patch.object(sweep, "loc_search", side_effect=loc_rate_limited),
                patch.object(sweep.time, "sleep"),
            ):
                result_path, summary_path = sweep.run(args)

            records = [
                json.loads(line)
                for line in result_path.read_text().splitlines()
            ]
            summary = json.loads(summary_path.read_text())

        self.assertEqual(len(records), 2)

        # LOC is called for the first query only; the 429 pauses it for this run.
        self.assertEqual(len(loc_calls), 1)

        # Results from the independent catalog survive the LOC failure.
        self.assertEqual(len(records[0]["results"]), 1)
        self.assertEqual(records[0]["status"], "PARTIAL")

        # The next LOC outcome is explicitly recorded as a skip/error,
        # never as a successful empty search.
        later_loc = records[1]["source_results"]["library_of_congress"]
        self.assertEqual(later_loc["status"], "ERROR")
        self.assertIn("429", later_loc.get("error", ""))
        self.assertIn("skip", later_loc.get("error", "").lower())

        self.assertEqual(summary["partial_queries"], 2)
        self.assertEqual(summary["error_queries"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
