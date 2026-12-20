"""Regression tests for the publication-research runner."""

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import run_published_research as runner


def args_for(directory, **overrides):
    values = {
        "output": directory,
        "max_queries": 6,
        "rows": 5,
        "delay": 0,
        "sources": ["internet_archive", "library_of_congress"],
        "dry_run": False,
        "families": None,
    }
    values.update(overrides)
    return Namespace(**values)


class PublishedResearchRunnerTests(unittest.TestCase):
    def test_dry_run_never_calls_catalogs(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                runner.SEARCHERS,
                {
                    "internet_archive": lambda *args: (
                        (_ for _ in ()).throw(
                            AssertionError("Internet Archive called")
                        )
                    ),
                    "library_of_congress": lambda *args: (
                        (_ for _ in ()).throw(
                            AssertionError("Library of Congress called")
                        )
                    ),
                },
            ):
                result_path, summary_path = runner.run(
                    args_for(directory, dry_run=True)
                )

            records = [
                json.loads(line)
                for line in result_path.read_text(encoding="utf-8").splitlines()
            ]
            summary = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(len(records), 6)
        self.assertTrue(all(r["status"] == "DRY_RUN" for r in records))
        self.assertTrue(all(not r["source_results"] for r in records))
        self.assertTrue(all(r["evidence_status"] == "NOT_VERIFIED" for r in records))
        self.assertTrue(summary["dry_run"])
        self.assertTrue(summary["human_review_required"])
        self.assertFalse(summary["evidence_promotion_performed"])

    def test_preserves_catalog_metadata_and_exact_query(self):
        result = {
            "source": "internet_archive",
            "record_id": "sample-publication-123",
            "title": "A Sample Rhode Island History",
            "creator": "Example Author",
            "date": "1901",
            "url": "https://archive.org/details/sample-publication-123",
            "description": "A controlled test record.",
        }

        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                runner.SEARCHERS,
                {"internet_archive": lambda session, query, rows: [result]},
            ):
                result_path, summary_path = runner.run(
                    args_for(
                        directory,
                        max_queries=1,
                        sources=["internet_archive"],
                    )
                )

            record = json.loads(result_path.read_text(encoding="utf-8").splitlines()[0])

        self.assertEqual(record["query"], '"Joan Greene" Quidnessett OR "Joane Greene" Rhode Island')
        self.assertEqual(record["source_results"]["internet_archive"]["results"][0], result)
        self.assertEqual(record["status"], "FOUND")
        self.assertEqual(record["evidence_status"], "NOT_VERIFIED")
        self.assertTrue(record["human_review_required"])

    def test_preserves_success_when_another_catalog_fails(self):
        result = {
            "source": "internet_archive",
            "record_id": "controlled-record",
            "title": "Controlled publication",
            "url": "https://example.org/record",
        }

        def catalog_failure(session, query, rows):
            raise RuntimeError("controlled catalog failure")

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.dict(
                    runner.SEARCHERS,
                    {
                        "internet_archive": lambda session, query, rows: [result],
                        "library_of_congress": catalog_failure,
                    },
                ),
                patch.object(runner.time, "sleep"),
            ):
                result_path, summary_path = runner.run(
                    args_for(directory, max_queries=1)
                )

            record = json.loads(result_path.read_text(encoding="utf-8").splitlines()[0])
            summary = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(record["status"], "PARTIAL")
        self.assertEqual(
            record["source_results"]["internet_archive"]["status"], "FOUND"
        )
        self.assertEqual(
            record["source_results"]["library_of_congress"]["status"], "ERROR"
        )
        self.assertEqual(record["results"][0]["record_id"], "controlled-record")
        self.assertEqual(summary["partial_queries"], 1)
        self.assertFalse(summary["evidence_promotion_performed"])

    def test_identity_cautions_survive_into_dry_run_records(self):
        with tempfile.TemporaryDirectory() as directory:
            result_path, _ = runner.run(
                args_for(directory, dry_run=True, max_queries=6)
            )
            records = [
                json.loads(line)
                for line in result_path.read_text(encoding="utf-8").splitlines()
            ]

        by_family = {record["family"]: record for record in records}

        self.assertTrue(any(
            "single confirmed appearance" in caution.lower()
            for caution in by_family["joan_published_research"]["cautions"]
        ))
        self.assertTrue(any(
            "identity" in caution.lower()
            and ("not established" in caution.lower()
                 or "must not be assumed" in caution.lower())
            for caution in by_family["samuel_gorton_crown_and_legal_strategy"]["cautions"]
        ))
        self.assertTrue(any(
            "roger williams" in caution.lower()
            for caution in by_family["unresolved_williams_identity"]["cautions"]
        ))
        self.assertTrue(all(
            record["evidence_status"] == "NOT_VERIFIED"
            for record in records
        ))

    def test_loc_429_and_503_pause_loc_but_keep_searching_ia(self):
        import requests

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
                        "record_id": f"controlled-{len(ia_calls)}",
                        "title": "Controlled publication",
                    }]

                def loc_limited(session, query, rows):
                    loc_calls.append(query)
                    raise rate_limit_error

                with tempfile.TemporaryDirectory() as directory:
                    with (
                        patch.dict(
                            runner.SEARCHERS,
                            {
                                "internet_archive": ia_result,
                                "library_of_congress": loc_limited,
                            },
                        ),
                        patch.object(runner.time, "sleep"),
                    ):
                        result_path, summary_path = runner.run(
                            args_for(directory, max_queries=2)
                        )

                    records = [
                        json.loads(line)
                        for line in result_path.read_text(
                            encoding="utf-8"
                        ).splitlines()
                    ]
                    summary = json.loads(
                        summary_path.read_text(encoding="utf-8")
                    )

                self.assertEqual(len(loc_calls), 1)
                self.assertEqual(len(ia_calls), 2)
                self.assertTrue(
                    all(record["status"] == "PARTIAL" for record in records)
                )

                later_loc = records[1]["source_results"]["library_of_congress"]
                self.assertEqual(later_loc["status"], "ERROR")
                self.assertIn(str(status_code), later_loc["error"])
                self.assertIn("skipped", later_loc["error"].lower())

                self.assertEqual(summary["partial_queries"], 2)
                self.assertFalse(summary["evidence_promotion_performed"])
                self.assertTrue(all(
                    record["evidence_status"] == "NOT_VERIFIED"
                    for record in records
                ))

    def test_unexpected_failure_preserves_previously_flushed_records(self):
        calls = 0

        def controlled_search(session, query, rows):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt("controlled interruption")
            return [{
                "source": "internet_archive",
                "record_id": "preserved-before-interruption",
                "title": "Controlled publication",
            }]

        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                runner.SEARCHERS,
                {"internet_archive": controlled_search},
            ):
                with self.assertRaises(KeyboardInterrupt):
                    runner.run(args_for(
                        directory,
                        sources=["internet_archive"],
                        max_queries=2,
                    ))

            result_files = list(
                Path(directory).glob("published-research-*.jsonl")
            )
            self.assertEqual(len(result_files), 1)

            records = [
                json.loads(line)
                for line in result_files[0].read_text(
                    encoding="utf-8"
                ).splitlines()
            ]

            self.assertEqual(len(records), 1)
            self.assertEqual(
                records[0]["results"][0]["record_id"],
                "preserved-before-interruption",
            )
            self.assertEqual(
                records[0]["evidence_status"],
                "NOT_VERIFIED",
            )

            summary_files = list(
                Path(directory).glob(
                    "published-research-*.summary.json"
                )
            )
            self.assertEqual(len(summary_files), 1)
            summary = json.loads(
                summary_files[0].read_text(encoding="utf-8")
            )
            self.assertEqual(summary["run_status"], "INTERRUPTED")
            self.assertEqual(summary["records_written"], 1)
            self.assertFalse(summary["evidence_promotion_performed"])
            self.assertTrue(summary["human_review_required"])
            self.assertIn(
                "controlled interruption",
                summary["interruption_reason"],
            )

    def test_interruption_writes_incomplete_summary_without_losing_records(self):
        calls = 0

        def controlled_search(session, query, rows):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt("controlled interruption")
            return [{
                "source": "internet_archive",
                "record_id": "preserved-before-interruption",
                "title": "Controlled publication",
            }]

        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                runner.SEARCHERS,
                {"internet_archive": controlled_search},
            ):
                with self.assertRaises(KeyboardInterrupt):
                    runner.run(args_for(
                        directory,
                        sources=["internet_archive"],
                        max_queries=2,
                    ))

            result_files = list(
                Path(directory).glob("published-research-*.jsonl")
            )
            summary_files = list(
                Path(directory).glob(
                    "published-research-*.summary.json"
                )
            )

            self.assertEqual(len(result_files), 1)
            self.assertEqual(len(summary_files), 1)

            records = [
                json.loads(line)
                for line in result_files[0].read_text(
                    encoding="utf-8"
                ).splitlines()
            ]
            summary = json.loads(
                summary_files[0].read_text(encoding="utf-8")
            )

        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0]["results"][0]["record_id"],
            "preserved-before-interruption",
        )
        self.assertEqual(records[0]["evidence_status"], "NOT_VERIFIED")
        self.assertEqual(summary["run_status"], "INTERRUPTED")
        self.assertEqual(summary["records_written"], 1)
        self.assertFalse(summary["evidence_promotion_performed"])
        self.assertTrue(summary["human_review_required"])
        self.assertIn("controlled interruption", summary["interruption_reason"])

    def test_separate_runs_never_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                runner.SEARCHERS,
                {
                    "internet_archive": lambda session, query, rows: [],
                },
            ):
                first = runner.run(args_for(
                    directory,
                    sources=["internet_archive"],
                    max_queries=1,
                ))
                second = runner.run(args_for(
                    directory,
                    sources=["internet_archive"],
                    max_queries=1,
                ))

            self.assertNotEqual(first[0], second[0])
            self.assertNotEqual(first[1], second[1])

            for path in (*first, *second):
                self.assertTrue(path.exists())

            self.assertEqual(
                len(list(Path(directory).glob("published-research-*.jsonl"))),
                2,
            )
            self.assertEqual(
                len(list(Path(directory).glob("published-research-*.summary.json"))),
                2,
            )


if __name__ == "__main__":
    unittest.main()
