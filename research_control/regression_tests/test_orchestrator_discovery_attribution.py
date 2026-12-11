#!/usr/bin/env python3
"""Regression tests for discovery provenance in role reports."""

from __future__ import annotations

from pathlib import Path
import sys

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
        "query": '"Richard Smith" ("Irish" OR "Ireland" OR "Ulster")',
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
