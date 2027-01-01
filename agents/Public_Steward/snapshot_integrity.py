
"""Integrity verification for read-only Public Steward context snapshots."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")

class IntegrityViolation(RuntimeError):
    """Raised when a protected research snapshot fails integrity checks."""

DOCUMENT_GROUPS = (
    "governing_documents",
    "research_knowledge_documents",
    "mission_documents",
    "reference_documents",
    "quest_documents",
    "correction_receipts",
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _resolve_snapshot_path(root: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Snapshot path must be a nonblank relative path.")

    candidate = Path(relative_path)

    if candidate.is_absolute():
        raise ValueError(
            "Snapshot paths must be relative to repository root."
        )

    resolved = (root / candidate).resolve()

    if resolved == root or root not in resolved.parents:
        raise ValueError("Snapshot path escapes repository root.")

    return resolved


def verify_document_snapshots(
    context: dict,
    root: Path,
    *,
    groups: tuple[str, ...] = DOCUMENT_GROUPS,
) -> list[dict[str, str]]:
    """Verify supplied document content and its live repository counterpart."""
    root = Path(root).resolve()
    verified = []
    seen_paths = set()

    for group in groups:
        documents = context.get(group)

        if not isinstance(documents, list):
            raise ValueError(f"{group} must be a list.")

        if group == "governing_documents" and not documents:
            raise ValueError("Current governing-document snapshots are required.")

        for document in documents:
            if not isinstance(document, dict):
                raise ValueError(f"Invalid document snapshot in {group}.")

            relative_path = document.get("path")
            expected_hash = document.get("sha256")
            content = document.get("content")

            if not isinstance(relative_path, str) or not relative_path.strip():
                raise ValueError(f"Snapshot in {group} is missing its path.")

            path = _resolve_snapshot_path(root, relative_path)

            if path in seen_paths:
                raise ValueError(f"Duplicate snapshot path: {relative_path}")
            seen_paths.add(path)

            if not isinstance(expected_hash, str) or not SHA256_PATTERN.fullmatch(expected_hash):
                raise ValueError(f"Invalid SHA-256 fingerprint: {relative_path}")

            if not isinstance(content, str):
                raise ValueError(f"Snapshot has no text content: {relative_path}")

            if not path.is_file():
                raise IntegrityViolation(f"Snapshot document missing: {relative_path}")

            snapshot_hash = _sha256(content.encode("utf-8"))
            live_hash = _sha256(path.read_bytes())

            if snapshot_hash != expected_hash or live_hash != expected_hash:
                raise IntegrityViolation(
                    f"Document changed or snapshot mismatch: {relative_path}"
                )

            verified.append({
                "path": relative_path,
                "sha256": expected_hash,
            })

    return verified



def verify_event_history_snapshot(context: dict, root: Path) -> dict[str, str]:
    """Verify raw Quest ledger bytes and the parsed history supplied to the model."""
    from tools.research_control.quest_events import (
        QUEST_ID_PATTERN,
        load_history_from_bytes,
    )

    root = Path(root).resolve()
    history_snapshot = context.get("event_history")

    if not isinstance(history_snapshot, dict):
        raise ValueError("Quest event history snapshot is required.")

    ledger_path = history_snapshot.get("ledger_path")
    ledger_hash = history_snapshot.get("ledger_sha256")
    history_hash = history_snapshot.get("history_sha256")
    events = history_snapshot.get("events")
    quest_id = context.get("quest_id")

    if not isinstance(quest_id, str) or not QUEST_ID_PATTERN.fullmatch(quest_id):
        raise ValueError(f"Invalid Quest ID: {quest_id!r}")

    if not isinstance(ledger_hash, str) or not SHA256_PATTERN.fullmatch(ledger_hash):
        raise ValueError("Invalid Quest ledger SHA-256 fingerprint.")

    if not isinstance(history_hash, str) or not SHA256_PATTERN.fullmatch(history_hash):
        raise ValueError("Invalid Quest history SHA-256 fingerprint.")

    if not isinstance(events, list) or not events:
        raise ValueError("Quest event history must contain validated events.")

    ledger = _resolve_snapshot_path(root, ledger_path)

    if not ledger.is_file():
        raise IntegrityViolation(f"Quest ledger missing: {ledger_path}")

    ledger_bytes = ledger.read_bytes()
    live_ledger_hash = _sha256(ledger_bytes)

    if live_ledger_hash != ledger_hash:
        raise IntegrityViolation("Quest ledger changed or fingerprint mismatch.")

    try:
        replayed_history = load_history_from_bytes(
            ledger_bytes,
            quest_id,
            ledger_label=str(ledger),
        )
    except ValueError as exc:
        raise IntegrityViolation(
            f"Quest ledger failed validation: {exc}"
        ) from exc

    supplied_content = json.dumps(
        events,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    replayed_content = json.dumps(
        replayed_history,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )

    supplied_hash = _sha256(supplied_content.encode("utf-8"))
    replayed_hash = _sha256(replayed_content.encode("utf-8"))

    if supplied_hash != history_hash or replayed_hash != history_hash:
        raise IntegrityViolation("Quest event history changed or snapshot mismatch.")

    if history_snapshot.get("event_count") != len(replayed_history):
        raise IntegrityViolation("Quest event count does not match the validated ledger.")

    if history_snapshot.get("latest_event_id") != replayed_history[-1]["event_id"]:
        raise IntegrityViolation("Latest Quest event ID does not match the validated ledger.")

    return {
        "ledger_path": ledger_path,
        "ledger_sha256": ledger_hash,
        "history_sha256": history_hash,
    }


def verify_context_snapshots(context: dict, root: Path) -> dict[str, Any]:
    """Verify all document groups and the Quest event history."""
    if not isinstance(context, dict):
        raise ValueError("Coordinator context must be an object.")

    documents = verify_document_snapshots(context, root)
    history = verify_event_history_snapshot(context, root)

    return {
        "documents": documents,
        "event_history": history,
    }
