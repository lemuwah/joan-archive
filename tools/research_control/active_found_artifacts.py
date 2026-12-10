#!/usr/bin/env python3
"""Read-only active view of the append-only Found Artifact and correction ledgers."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

from research_control.tools import append_event


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACT_LEDGER = ROOT / "research_control" / "found_artifacts.jsonl"
DEFAULT_CORRECTION_LEDGER = ROOT / "research_control" / "corrections.jsonl"


def _read_jsonl(path: Path, label: str) -> tuple[list[tuple[int, Any]], list[str]]:
    """Read JSONL without modifying it; preserve line numbers for diagnostics."""
    rows: list[tuple[int, Any]] = []
    diagnostics: list[str] = []

    if not path.exists():
        return rows, diagnostics

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return rows, [f"{label} ledger cannot be read: {path}: {exc}"]

    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            rows.append((line_number, json.loads(line)))
        except json.JSONDecodeError as exc:
            diagnostics.append(
                f"{label} ledger line {line_number} has invalid JSON: {exc}"
            )

    return rows, diagnostics


def _schema_errors(kind: str, record: Any) -> list[str]:
    if not isinstance(record, dict):
        return ["record must be a JSON object"]
    return append_event.validate(record, append_event.load_schema(kind))


def load_active_found_artifacts(
    *,
    artifact_ledger: Path | None = None,
    correction_ledger: Path | None = None,
) -> dict[str, Any]:
    """Return active artifacts, withdrawn IDs, and visible data-quality diagnostics.

    Only schema-valid correction records with unique correction IDs can
    affect the active view. A matching WITHDRAWN correction excludes the
    artifact from active use but never changes either source ledger.

    Other correction dispositions do not reverse a withdrawal. Conflicting
    valid dispositions are reported while the withdrawal remains in force.
    Malformed or duplicate corrections never silently hide an artifact.
    """
    artifact_path = Path(artifact_ledger or DEFAULT_ARTIFACT_LEDGER)
    correction_path = Path(correction_ledger or DEFAULT_CORRECTION_LEDGER)

    artifact_rows, artifact_diagnostics = _read_jsonl(
        artifact_path, "Found Artifact"
    )
    correction_rows, correction_diagnostics = _read_jsonl(
        correction_path, "Correction"
    )
    diagnostics = artifact_diagnostics + correction_diagnostics

    valid_artifacts: list[tuple[int, dict[str, Any]]] = []
    for line_number, record in artifact_rows:
        errors = _schema_errors("artifact", record)
        if errors:
            diagnostics.append(
                f"Found Artifact line {line_number} rejected by schema: "
                + "; ".join(errors)
            )
            continue
        valid_artifacts.append((line_number, record))

    artifact_id_counts = Counter(
        record["artifact_id"] for _, record in valid_artifacts
    )
    duplicate_artifact_ids = {
        artifact_id
        for artifact_id, count in artifact_id_counts.items()
        if count > 1
    }
    for artifact_id in sorted(duplicate_artifact_ids):
        diagnostics.append(
            f"Duplicate Found Artifact ID {artifact_id!r}; all rows with "
            "that ID are excluded from the active view."
        )

    correction_id_counts = Counter(
        record.get("correction_id")
        for _, record in correction_rows
        if isinstance(record, dict)
        and isinstance(record.get("correction_id"), str)
    )

    valid_corrections: list[tuple[int, dict[str, Any]]] = []
    for line_number, record in correction_rows:
        errors = _schema_errors("correction", record)
        if errors:
            diagnostics.append(
                f"Correction line {line_number} rejected by schema: "
                + "; ".join(errors)
            )
            continue

        correction_id = record["correction_id"]
        if correction_id_counts[correction_id] > 1:
            diagnostics.append(
                f"Duplicate correction_id {correction_id!r}; correction "
                f"at line {line_number} is not applied."
            )
            continue

        valid_corrections.append((line_number, record))

    dispositions_by_target: dict[str, set[str]] = defaultdict(set)
    withdrawal_ids_by_target: dict[str, list[str]] = defaultdict(list)

    for _, correction in valid_corrections:
        disposition = correction["disposition"]
        for target_ref in correction["target_refs"]:
            dispositions_by_target[target_ref].add(disposition)
            if disposition == "WITHDRAWN":
                withdrawal_ids_by_target[target_ref].append(
                    correction["correction_id"]
                )

    known_artifact_ids = {
        record["artifact_id"] for _, record in valid_artifacts
    }
    withdrawn_ids = set(withdrawal_ids_by_target) & known_artifact_ids

    for artifact_id in sorted(withdrawn_ids):
        dispositions = dispositions_by_target[artifact_id]
        if len(dispositions) > 1:
            diagnostics.append(
                f"Conflicting correction dispositions target "
                f"{artifact_id!r}: {', '.join(sorted(dispositions))}. "
                "WITHDRAWN remains in force; review the correction history."
            )

    active_artifacts = [
        record
        for _, record in valid_artifacts
        if record["artifact_id"] not in withdrawn_ids
        and record["artifact_id"] not in duplicate_artifact_ids
    ]

    return {
        "active_artifacts": active_artifacts,
        "withdrawn_artifact_ids": sorted(withdrawn_ids),
        "diagnostics": diagnostics,
    }
