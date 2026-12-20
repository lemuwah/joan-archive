import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import requests
from unittest.mock import patch

import run_network_trace as runner


def args_for(directory, **overrides):
    values = {
        "output": directory,
        "max_queries": 2,
        "rows": 3,
        "delay": 0,
        "sources": ["internet_archive", "library_of_congress"],
        "dry_run": False,
        "families": None,
    }
    values.update(overrides)
    return Namespace(**values)


class NetworkTraceRunnerTests(unittest.TestCase):
    def test_small_dry_run_samples_multiple_families(self):
        with tempfile.TemporaryDirectory() as directory:
            result_path, summary_path = runner.run(
                args_for(
                    directory,
                    max_queries=5,
                    sources=["internet_archive"],
                    dry_run=True,
                )
            )
            records = [
                json.loads(line)
                for line in result_path.read_text().splitlines()
            ]
            summary = json.loads(summary_path.read_text())

        self.assertEqual(len(records), 5)
        self.assertGreaterEqual(len({r["family"] for r in records}), 5)
        self.assertEqual(summary["queries_selected"], 5)
        self.assertTrue(all(r["status"] == "DRY_RUN" for r in records))
        self.assertTrue(all(r["evidence_status"] == "NOT_VERIFIED" for r in records))
        self.assertTrue(summary["human_review_required"])
        self.assertFalse(summary["evidence_promotion_performed"])


    def test_preserves_partial_source_failure(self):
        def ia_ok(session, query, rows):
            return [{
                "source": "internet_archive",
                "record_id": "controlled-record",
                "title": "Controlled test result",
                "url": "https://example.org/record",
            }]

        def loc_down(session, query, rows):
            raise RuntimeError("controlled 503-like failure")

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.dict(runner.SEARCHERS, {
                    "internet_archive": ia_ok,
                    "library_of_congress": loc_down,
                }),
                patch.object(runner.time, "sleep"),
            ):
                result_path, summary_path = runner.run(args_for(directory))

            records = [
                json.loads(line)
                for line in result_path.read_text().splitlines()
            ]
            summary = json.loads(summary_path.read_text())

        self.assertEqual(len(records), 2)
        self.assertTrue(all(r["status"] == "PARTIAL" for r in records))
        self.assertTrue(all(
            r["source_results"]["internet_archive"]["status"] == "FOUND"
            for r in records
        ))
        self.assertTrue(all(
            r["source_results"]["library_of_congress"]["status"] == "ERROR"
            for r in records
        ))
        self.assertEqual(summary["partial_queries"], 2)
        self.assertFalse(summary["evidence_promotion_performed"])
        self.assertTrue(summary["human_review_required"])

    def test_loc_429_and_503_pause_loc_but_keep_searching_ia(self):
        for status_code in (429, 503):
            with self.subTest(status_code=status_code):
                response = requests.Response()
                response.status_code = status_code
                response.headers["Retry-After"] = "60"
                rate_limit_error = requests.HTTPError(
                    f"HTTP {status_code}", response=response
                )

                loc_calls = []
                ia_calls = []

                def ia_result(session, query, rows):
                    ia_calls.append(query)
                    return [{
                        "source": "internet_archive",
                        "record_id": "controlled-test-record",
                        "title": "Controlled test result",
                    }]

                def loc_limited(session, query, rows):
                    loc_calls.append(query)
                    raise rate_limit_error

                with tempfile.TemporaryDirectory() as directory:
                    with (
                        patch.dict(runner.SEARCHERS, {
                            "internet_archive": ia_result,
                            "library_of_congress": loc_limited,
                        }),
                        patch.object(runner.time, "sleep"),
                    ):
                        result_path, summary_path = runner.run(
                            args_for(directory, max_queries=2)
                        )

                    records = [
                        json.loads(line)
                        for line in result_path.read_text().splitlines()
                    ]
                    summary = json.loads(summary_path.read_text())

                self.assertEqual(len(loc_calls), 1)
                self.assertEqual(len(ia_calls), 2)
                self.assertTrue(all(r["status"] == "PARTIAL" for r in records))

                later_loc = records[1]["source_results"]["library_of_congress"]
                self.assertEqual(later_loc["status"], "ERROR")
                self.assertIn(str(status_code), later_loc["error"])
                self.assertIn("skipped", later_loc["error"].lower())

                self.assertEqual(summary["partial_queries"], 2)
                self.assertEqual(summary["error_queries"], 0)
                self.assertFalse(summary["evidence_promotion_performed"])

    def test_dry_run_does_not_call_catalogs(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(runner, "ia_search", side_effect=AssertionError("network called")),
                patch.object(runner, "loc_search", side_effect=AssertionError("network called")),
            ):
                result_path, summary_path = runner.run(
                    args_for(directory, sources=["internet_archive"], dry_run=True)
                )

            records = [
                json.loads(line)
                for line in result_path.read_text().splitlines()
            ]
            summary = json.loads(summary_path.read_text())

        self.assertEqual(len(records), 2)
        self.assertTrue(all(r["status"] == "DRY_RUN" for r in records))
        self.assertTrue(all(not r["source_results"] for r in records))
        self.assertTrue(summary["dry_run"])

    def test_separate_runs_never_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(runner.SEARCHERS, {
                "internet_archive": lambda session, query, rows: [],
            }):
                first = runner.run(args_for(
                    directory, sources=["internet_archive"], max_queries=1
                ))
                second = runner.run(args_for(
                    directory, sources=["internet_archive"], max_queries=1
                ))

            self.assertNotEqual(first[0], second[0])
            self.assertNotEqual(first[1], second[1])
            for path in (*first, *second):
                self.assertTrue(path.exists())

    def test_explicit_family_selection_includes_requested_routes(self):
        requested = [
            "burial_gravestone_trace",
            "burial_place_relocation_trace",
            "1676_potuck_peace_negotiation",
            "absolom_name_and_record_trail",
        ]
        selected = runner.select_diverse_queries(
            runner.build_network_trace_plan(),
            4,
            families=requested,
        )
        self.assertEqual({item["family"] for item in selected}, set(requested))
        self.assertTrue(all(item["status"] == "PLANNED_NOT_RUN" for item in selected))
        self.assertTrue(all(item["evidence_status"] == "NOT_VERIFIED" for item in selected))

    def test_unknown_family_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown family name"):
            runner.select_diverse_queries(
                runner.build_network_trace_plan(),
                1,
                families=["burial_gravestone_trcae"],
            )

    def test_limit_smaller_than_requested_family_count_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "must be at least"):
            runner.select_diverse_queries(
                runner.build_network_trace_plan(),
                2,
                families=[
                    "burial_gravestone_trace",
                    "burial_place_relocation_trace",
                    "1676_potuck_peace_negotiation",
                ],
            )

    def test_default_selection_remains_unchanged(self):
        plan = runner.build_network_trace_plan()
        selected = runner.select_diverse_queries(plan, 5)
        self.assertEqual(
            [item["family"] for item in selected],
            [
                "john_smith_financial",
                "john_smith_service",
                "smith_network_without_john",
                "named_local_associates",
                "named_vessel_welcome",
            ],
        )

    def test_invalid_query_limit_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                runner.run(args_for(directory, max_queries=0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
