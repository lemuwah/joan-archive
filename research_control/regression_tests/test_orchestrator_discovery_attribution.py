#!/usr/bin/env python3
"""Regression tests for discovery provenance and model-report attribution."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORCHESTRATOR_DIR = ROOT / "tools" / "multi_agent_daily"

if str(ORCHESTRATOR_DIR) not in sys.path:
    sys.path.insert(0, str(ORCHESTRATOR_DIR))

import orchestrate


def make_associate_lead() -> dict:
    return {
        "person_name": 'John Nawham ("Stonewall John")',
        "person_page": "people/John_Nawham.md",
        "discovery_atom": "Richard Smith",
        "discovery_field": "Documented associates",
        "discovery_status": "EXPLICIT",
        "relationship_context": "",
        "lens": "irish_scottish_migration",
        "query": (
            '"Richard Smith" ("Irish" OR "Ireland" OR "Ulster" '
            'OR "Scotland" OR "Scottish" OR "Donegal" OR "servant")'
        ),
        "result": {
            "title": "Unrelated catalog item about a seventeenth-century bishop",
            "record_id": "SYNTHETIC-001",
            "url": "https://example.invalid/SYNTHETIC-001",
            "description": "A catalog description with no model search terms.",
        },
    }


def test_query_and_originating_lens_do_not_create_model_match() -> None:
    lead = make_associate_lead()
    profile = {
        "search_terms": ["Irish", "Ireland", "Ulster", "Donegal", "servant"],
    }

    matching = orchestrate.model_leads(profile, [lead])

    assert lead not in matching, (
        "A model must not select a lead merely because its originating "
        "query or lens contains the model's search vocabulary."
    )

    result_match = make_associate_lead()
    result_match["result"]["description"] = (
        "A catalog description explicitly mentioning Irish records."
    )
    matching = orchestrate.model_leads(profile, [result_match])

    assert result_match in matching, (
        "Vocabulary in returned-result metadata should still surface "
        "a lead for inspection; it must not establish source relevance."
    )


def test_role_report_preserves_discovery_provenance(tmp_path: Path) -> None:
    lead = make_associate_lead()

    report_dir = tmp_path / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)

    orchestrate.write_logic(
        role="explorer",
        date="2099-01-01",
        records=[],
        leads=[lead],
        output_dir=report_dir,
        role_output=tmp_path / "role-output",
    )

    report = (report_dir / "explorer.md").read_text(
        encoding="utf-8"
    )

    for value in (
        'John Nawham ("Stonewall John")',
        "Richard Smith",
        "Documented associates",
        "EXPLICIT",
        "not assessed",
    ):
        assert value.lower() in report.lower(), (
            f"Role report must preserve or explicitly qualify {value!r}"
        )

    assert "relationship context: not recorded" in report.lower(), (
        "Missing relationship context must not be invented."
    )


def test_model_report_distinguishes_vocabulary_from_relevance(
    tmp_path: Path,
) -> None:
    lead = make_associate_lead()
    lead["result"]["title"] = "Ireland: a synthetic catalog title"

    profile = {
        "name": "Synthetic model",
        "status": "OPEN",
        "repositories": ["Synthetic repository"],
        "confirm": "A primary record establishes the identity.",
        "disconfirm": "A primary record establishes a different identity.",
        "caution": "Search vocabulary is not evidence.",
    }

    report_path = orchestrate.write_model_report(
        model_id="TEST",
        profile=profile,
        date="2099-01-01",
        leads=[lead],
        output_dir=tmp_path / "models",
        role_output=tmp_path / "role-output",
    )

    report = report_path.read_text(encoding="utf-8")

    assert "vocabulary" in report.lower()
    assert "relevance: not assessed" in report.lower()
    assert "Richard Smith" in report
    assert "Documented associates" in report
    assert "relationship context: not recorded" in report.lower()


if __name__ == "__main__":
    test_query_and_originating_lens_do_not_create_model_match()
    with __import__("tempfile").TemporaryDirectory() as directory:
        test_role_report_preserves_discovery_provenance(Path(directory))
    with __import__("tempfile").TemporaryDirectory() as directory:
        test_model_report_distinguishes_vocabulary_from_relevance(Path(directory))
    print("ORCHESTRATOR DISCOVERY ATTRIBUTION REGRESSION TESTS: PASS")
