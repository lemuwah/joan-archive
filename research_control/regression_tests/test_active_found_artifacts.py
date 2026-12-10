#!/usr/bin/env python3
"""Regression tests for the read-only active Found Artifact view."""

import json
from pathlib import Path

from tools.research_control.active_found_artifacts import (
    load_active_found_artifacts,
)


TIMESTAMP = "2026-11-21T12:00:00Z"


def artifact(artifact_id: str) -> dict:
    return {
        "artifact_id": artifact_id,
        "found_at": TIMESTAMP,
        "search_ref": {
            "search_id": "SEARCH-SYNTHETIC",
            "target_id": "TARGET-SYNTHETIC",
            "execution_event_id": "EVT-SYNTHETIC",
        },
        "source": {"name": "synthetic-test", "access_method": "DATABASE"},
        "locator": {"record_identifier": "SYNTHETIC-ONLY"},
        "discovery": {
            "matched_terms": [],
            "title": "Synthetic test artifact",
            "description": "Test fixture only; not historical evidence.",
        },
        "person_slots": [],
        "provenance": {
            "actor_type": "SYSTEM",
            "actor": "regression-test",
            "platform": "joan-archive",
            "recorded_at": TIMESTAMP,
        },
    }


def correction(
    correction_id: str,
    target_id: str,
    disposition: str = "WITHDRAWN",
) -> dict:
    return {
        "correction_id": correction_id,
        "timestamp": TIMESTAMP,
        "correction_type": "STATUS_REVISION",
        "target_refs": [target_id],
        "reason": "Synthetic regression fixture only.",
        "disposition": disposition,
        "provenance": {
            "actor_type": "HUMAN",
            "actor": "synthetic-test",
            "platform": "joan-archive",
            "recorded_at": TIMESTAMP,
        },
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def test_withdrawals_exclude_only_matching_artifacts(tmp_path):
    artifacts = [
        artifact("ARTIFACT-ONE"),
        artifact("ARTIFACT-TWO"),
        artifact("ARTIFACT-ACTIVE"),
    ]
    corrections = [
        correction("CORR-000001", "ARTIFACT-ONE"),
        correction("CORR-000002", "ARTIFACT-TWO"),
    ]
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, artifacts)
    write_jsonl(correction_path, corrections)
    before_artifacts = artifact_path.read_bytes()
    before_corrections = correction_path.read_bytes()

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert [row["artifact_id"] for row in result["active_artifacts"]] == [
        "ARTIFACT-ACTIVE"
    ]
    assert result["withdrawn_artifact_ids"] == [
        "ARTIFACT-ONE",
        "ARTIFACT-TWO",
    ]
    assert result["diagnostics"] == []
    assert artifact_path.read_bytes() == before_artifacts
    assert correction_path.read_bytes() == before_corrections


def test_malformed_correction_does_not_hide_artifact(tmp_path):
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, [artifact("ARTIFACT-KEEP")])
    correction_path.write_text(
        json.dumps(correction("CORR-BAD", "ARTIFACT-KEEP")) + "\n",
        encoding="utf-8",
    )

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert [row["artifact_id"] for row in result["active_artifacts"]] == [
        "ARTIFACT-KEEP"
    ]
    assert result["withdrawn_artifact_ids"] == []
    assert any("rejected by schema" in item for item in result["diagnostics"])


def test_duplicate_correction_id_does_not_hide_artifact(tmp_path):
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, [artifact("ARTIFACT-KEEP")])
    write_jsonl(
        correction_path,
        [
            correction("CORR-000001", "ARTIFACT-KEEP"),
            correction("CORR-000001", "ARTIFACT-KEEP"),
        ],
    )

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert [row["artifact_id"] for row in result["active_artifacts"]] == [
        "ARTIFACT-KEEP"
    ]
    assert result["withdrawn_artifact_ids"] == []
    assert any("Duplicate correction_id" in item for item in result["diagnostics"])


def test_withdrawal_is_sticky_and_conflict_is_reported(tmp_path):
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, [artifact("ARTIFACT-WITHDRAWN")])
    write_jsonl(
        correction_path,
        [
            correction("CORR-000001", "ARTIFACT-WITHDRAWN", "WITHDRAWN"),
            correction("CORR-000002", "ARTIFACT-WITHDRAWN", "REOPENED"),
        ],
    )

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert result["active_artifacts"] == []
    assert result["withdrawn_artifact_ids"] == ["ARTIFACT-WITHDRAWN"]
    assert any("Conflicting correction dispositions" in item
               for item in result["diagnostics"])


def test_malformed_json_line_does_not_hide_artifact(tmp_path):
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, [artifact("ARTIFACT-KEEP")])
    correction_path.write_text("{not-json}\n", encoding="utf-8")

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert [row["artifact_id"] for row in result["active_artifacts"]] == [
        "ARTIFACT-KEEP"
    ]
    assert any("invalid JSON" in item for item in result["diagnostics"])


def test_non_withdrawal_correction_keeps_artifact_active(tmp_path):
    artifact_path = tmp_path / "found_artifacts.jsonl"
    correction_path = tmp_path / "corrections.jsonl"
    write_jsonl(artifact_path, [artifact("ARTIFACT-KEEP")])
    write_jsonl(
        correction_path,
        [correction("CORR-000003", "ARTIFACT-KEEP", "REOPENED")],
    )

    result = load_active_found_artifacts(
        artifact_ledger=artifact_path,
        correction_ledger=correction_path,
    )

    assert [row["artifact_id"] for row in result["active_artifacts"]] == [
        "ARTIFACT-KEEP"
    ]
    assert result["withdrawn_artifact_ids"] == []
    assert result["diagnostics"] == []
