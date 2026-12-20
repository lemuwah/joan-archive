#!/usr/bin/env python3
"""Regression tests for discovery provenance in role reports."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
ORCHESTRATOR_DIR = ROOT / "tools" / "multi_agent_daily"
DAILY_RESEARCH_DIR = ROOT / "tools" / "daily_research"

for directory in (ORCHESTRATOR_DIR, DAILY_RESEARCH_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import orchestrate
from sweep import LENSES


def make_associate_lead() -> dict:
    return {
        "person_name": 'John Nawham ("Stonewall John")',
        "person_page": "people/John_Nawham.md",
        "discovery_atom": "Richard Smith",
        "discovery_field": "Documented associates",
        "discovery_status": "EXPLICIT",
        "relationship_context": "",
        "lens": "migration_mobility_records",
        "query": '"Richard Smith" ("emigrant" OR "immigrant" OR "passenger" OR "passage")',
        "result": {
            "title": "Unrelated catalog item about a seventeenth-century bishop",
            "record_id": "SYNTHETIC-001",
            "url": "https://example.invalid/SYNTHETIC-001",
            "description": "A catalog description with no assessed relevance.",
        },
    }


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

    report = (report_dir / "explorer.md").read_text(encoding="utf-8")

    for value in (
        'John Nawham ("Stonewall John")',
        "Richard Smith",
        "Documented associates",
        "EXPLICIT",
        "not assessed",
        "relationship context: not recorded",
        "Unrelated catalog item",
        "https://example.invalid/SYNTHETIC-001",
    ):
        assert value.lower() in report.lower(), (
            f"Role report must preserve or explicitly qualify {value!r}"
        )

    assert "does not establish" in report.lower(), (
        "The report must distinguish discovery provenance from evidence."
    )


def test_reframed_lenses_are_active_and_retired_names_are_absent():
    expected = {
        "migration_mobility_records",
        "labor_service_and_contract_records",
        "enslavement_captivity_and_freedom_records",
        "indigenous_history_land_authority_records",
    }
    retired = {
        "irish_scottish_migration",
        "servant_indentured_status",
        "enslavement_captivity_status",
        "narragansett_indigenous_context",
    }

    assert expected.issubset(LENSES)
    assert retired.isdisjoint(LENSES)


def test_sensitive_historical_terms_are_retrieval_vocabulary_only():
    enslavement_terms = LENSES["enslavement_captivity_and_freedom_records"]
    for term in ("Negro", "mulatto", "manumission", "freedom"):
        assert term in enslavement_terms

    indigenous_terms = LENSES["indigenous_history_land_authority_records"]
    for term in ("Narragansett", "Niantic", "sachem", "Indian land", "Indian deed"):
        assert term in indigenous_terms
    assert "Indian" not in indigenous_terms

    migration_terms = LENSES["migration_mobility_records"]
    for term in (
        "Irish", "Scottish", "Ireland", "Ulster", "emigrant",
        "immigrant", "passenger", "passage",
    ):
        assert term in migration_terms

    labor_terms = LENSES["labor_service_and_contract_records"]
    for term in (
        "servant", "indentured", "bond servant", "redemptioner",
        "apprentice", "master", "indenture", "contract",
    ):
        assert term in labor_terms
