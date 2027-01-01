"""Bounded, history-preserving writer for Quest research workbenches."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from . import file_lock as fcntl
    from .quest_events import append_event_with_generated_id, load_history
else:
    import file_lock as fcntl
    from quest_events import append_event_with_generated_id, load_history


ROOT = Path(__file__).resolve().parents[2]
QUEST_ID = "QUEST-JOANE-GREENE-LIFE-001"

WORKBENCH_FILES = frozenset({
    "archive_connections.md",
    "chronology.md",
    "coverage.md",
    "found.md",
    "knows.md",
    "learning.md",
    "legal_and_everyday_world.md",
    "legal_transactional_climate.md",
    "method_lessons.md",
    "migration_mobility_diaspora.md",
    "next.md",
    "thinks.md",
    "whiteboard.md",
})

CORRECTION_REQUIRED_FIELDS = (
    "affected_artifact",
    "prior_state",
    "defect",
    "source_references",
    "proposed_disposition",
    "uncertainty",
    "author",
    "review_status",
)

RECEIPT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def _quest_root(quest_id: str) -> Path:
    if quest_id != QUEST_ID:
        raise ValueError("This writer is restricted to its configured Quest")

    root = ROOT / "research_queue" / "quests" / quest_id
    for component in (
        ROOT / "research_queue",
        ROOT / "research_queue" / "quests",
        root,
    ):
        if component.is_symlink():
            raise ValueError(
                f"Quest path component may not be a symlink: {component}"
            )
    if not root.is_dir():
        raise FileNotFoundError(f"Quest directory does not exist: {root}")
    if root.resolve() != root:
        raise ValueError("Quest directory resolves outside its expected path")
    return root


def _safe_ledger(root: Path, ledger: Path | None) -> Path:
    expected = root / "events.jsonl"
    if ledger is not None and Path(ledger) != expected:
        raise ValueError("Writer may use only this Quest's events.jsonl")
    if expected.is_symlink() or not expected.is_file():
        raise ValueError("Quest event ledger must be an existing regular file")
    if expected.resolve() != expected:
        raise ValueError("Quest event ledger resolves outside the Quest")
    return expected


def _safe_existing_workbench(root: Path, filename: str) -> Path:
    if filename not in WORKBENCH_FILES:
        raise ValueError(f"Workbench is not writable: {filename}")

    path = root / filename
    if path.is_symlink():
        raise ValueError("Workbench file may not be a symlink")
    if not path.is_file():
        raise FileNotFoundError(f"Existing workbench not found: {filename}")
    if path.resolve().parent != root.resolve():
        raise ValueError("Workbench path escaped the Quest directory")
    return path


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_child_directory(
    parent: Path,
    name: str,
    *,
    create: bool = False,
) -> Path:
    """Resolve one Quest-owned directory without following symlink components."""
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("Directory name must be a single safe path component")
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError(f"Parent directory is unsafe: {parent}")

    child = parent / name
    if child.is_symlink():
        raise ValueError(f"Symlink directories are not permitted: {child}")

    if create:
        child.mkdir(exist_ok=True)
    elif not child.is_dir():
        raise ValueError(f"Required directory does not exist: {child}")

    if child.resolve().parent != parent.resolve():
        raise ValueError(f"Directory resolves outside its expected parent: {child}")
    return child


def _atomic_replace(path: Path, data: bytes) -> None:
    """Replace one file through a same-directory temporary file."""
    temp = path.with_name(
        f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp"
    )
    descriptor = os.open(
        temp,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def _write_new_file(path: Path, data: bytes) -> None:
    """Create a new file only; never replace an existing path."""
    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _latest_parent(quest_id: str, ledger: Path) -> str:
    history = load_history(ledger, quest_id)
    if not history:
        raise ValueError("Quest event history is empty")
    return history[-1]["event_id"]


def _record_event(
    quest_id: str,
    ledger: Path,
    event_type: str,
    description: str,
    details: dict[str, Any],
    anchor_references: list[str] | None = None,
) -> str:
    parent_id = _latest_parent(quest_id, ledger)
    fields = {
        "quest_id": quest_id,
        "event_type": event_type,
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_id,
        "recorded_on": datetime.now(timezone.utc).date().isoformat(),
        "actor": "Public Steward (Stewie)",
        "description": description,
        "details": details,
        "limitations": [
            "Internal Quest workbench operation only.",
            "This event does not promote evidence or establish a historical conclusion.",
        ],
    }
    if anchor_references:
        fields["anchor_references"] = anchor_references

    return append_event_with_generated_id(fields, quest_id, ledger)


def update_workbench(
    quest_id: str,
    filename: str,
    new_content: str,
    rationale: str,
    ledger: Path | None = None,
) -> dict[str, str]:
    """Revise one approved workbench, preserving its previous bytes."""
    if not isinstance(new_content, str) or not new_content.strip():
        raise ValueError("New workbench content must be non-empty text")
    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("A rationale is required")

    root = _quest_root(quest_id)
    target = _safe_existing_workbench(root, filename)
    ledger = _safe_ledger(root, ledger)

    lock_path = root / "quest_workbench_writer.lock"
    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            if target.is_symlink():
                raise ValueError("Workbench target may not be a symlink")

            history_dir = _safe_child_directory(
                root, "workbench_history", create=True
            )

            old_bytes = target.read_bytes()
            new_bytes = new_content.encode("utf-8")
            old_hash = _sha256(old_bytes)
            new_hash = _sha256(new_bytes)

            if old_bytes == new_bytes:
                raise ValueError("New content is identical to existing content")

            snapshot_dir = _safe_child_directory(
                history_dir, filename, create=True
            )

            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            snapshot_name = f"{stamp}-{time.time_ns()}-{old_hash[:12]}.bak"
            snapshot = snapshot_dir / snapshot_name
            _write_new_file(snapshot, old_bytes)

            _atomic_replace(target, new_bytes)

            try:
                event_id = _record_event(
                    quest_id,
                    ledger,
                    "QUEST_WORKBENCH_UPDATED",
                    f"Stewie revised the Quest workbench {filename}.",
                    {
                        "artifact": filename,
                        "operation": "replace_with_preserved_snapshot",
                        "previous_sha256": old_hash,
                        "new_sha256": new_hash,
                        "snapshot": snapshot.relative_to(root).as_posix(),
                        "rationale": rationale,
                        "evidence_promotion": False,
                    },
                )
            except Exception as event_error:
                try:
                    _atomic_replace(target, old_bytes)
                except Exception as restore_error:
                    raise RuntimeError(
                        "Event recording failed AND automatic restoration "
                        f"failed. Previous snapshot preserved at {snapshot}. "
                        f"Event error: {event_error}; restore error: {restore_error}"
                    ) from restore_error
                raise RuntimeError(
                    "Event recording failed; previous workbench content "
                    "was restored. The preserved snapshot remains available."
                ) from event_error

            return {
                "event_id": event_id,
                "artifact": filename,
                "previous_sha256": old_hash,
                "new_sha256": new_hash,
                "snapshot": str(snapshot.relative_to(root)),
            }
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)



def append_workbench(
    quest_id: str,
    filename: str,
    entry_type: str,
    epistemic_status: str,
    body: str,
    rationale: str,
    source_references: list[str] | None = None,
    ledger: Path | None = None,
) -> dict[str, str]:
    """Append a classified research entry while preserving prior work."""
    allowed_types = {
        "NOTE", "THINKING", "QUESTION", "FINDING",
        "LEARNING", "KNOWLEDGE", "RESEARCH_LOG",
    }
    allowed_statuses = {
        "AI_PROPOSAL", "SOURCE_LOCATED", "SOURCE_OBSERVATION",
        "SOURCE_INSPECTED", "CORROBORATED", "CONTESTED",
        "UNRESOLVED", "UNKNOWN",
    }

    if entry_type not in allowed_types:
        raise ValueError(f"Unsupported workbench entry type: {entry_type}")
    if epistemic_status not in allowed_statuses:
        raise ValueError(f"Unsupported epistemic status: {epistemic_status}")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("Entry body must be non-empty text")
    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("A rationale is required")

    if source_references is None:
        source_references = []
    if (
        not isinstance(source_references, list)
        or any(not isinstance(item, str) or not item.strip()
               for item in source_references)
    ):
        raise ValueError("source_references must be a list of non-empty strings")

    root = _quest_root(quest_id)
    target = _safe_existing_workbench(root, filename)
    ledger = _safe_ledger(root, ledger)
    lock_path = root / "quest_workbench_writer.lock"

    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            target = _safe_existing_workbench(root, filename)
            history_dir = _safe_child_directory(
                root, "workbench_history", create=True
            )
            snapshot_dir = _safe_child_directory(
                history_dir, filename, create=True
            )

            old_bytes = target.read_bytes()
            old_hash = _sha256(old_bytes)
            recorded_at = datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            )

            lines = [
                f"## {entry_type.replace('_', ' ').title()} — {recorded_at}",
                "",
                f"- **Entry type:** {entry_type}",
                f"- **Epistemic status:** {epistemic_status}",
                f"- **Rationale:** {rationale}",
                "- **Source references:**",
            ]
            if source_references:
                lines.extend(f"  - {reference}" for reference in source_references)
            else:
                lines.append("  - None supplied")

            lines.extend(["", body.strip(), ""])
            entry_bytes = "\n".join(lines).encode("utf-8")

            separator = (
                b""
                if not old_bytes
                else (b"" if old_bytes.endswith(b"\n\n")
                      else b"\n" if old_bytes.endswith(b"\n")
                      else b"\n\n")
            )
            new_bytes = old_bytes + separator + entry_bytes
            new_hash = _sha256(new_bytes)

            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            snapshot_name = (
                f"{stamp}-{time.time_ns()}-{old_hash[:12]}.bak"
            )
            snapshot = snapshot_dir / snapshot_name
            _write_new_file(snapshot, old_bytes)

            _atomic_replace(target, new_bytes)

            try:
                event_id = _record_event(
                    quest_id,
                    ledger,
                    "QUEST_WORKBENCH_ENTRY_APPENDED",
                    f"Stewie appended a {entry_type.lower()} entry to {filename}.",
                    {
                        "artifact": filename,
                        "operation": "append_with_preserved_snapshot",
                        "entry_type": entry_type,
                        "epistemic_status": epistemic_status,
                        "previous_sha256": old_hash,
                        "new_sha256": new_hash,
                        "snapshot": snapshot.relative_to(root).as_posix(),
                        "rationale": rationale,
                        "source_references": source_references,
                        "evidence_promotion": False,
                        "public_material_changed": False,
                    },
                    anchor_references=source_references or None,
                )
            except Exception as event_error:
                try:
                    _atomic_replace(target, old_bytes)
                except Exception as restore_error:
                    raise RuntimeError(
                        "Event recording failed AND automatic restoration "
                        f"failed. Previous snapshot preserved at {snapshot}. "
                        f"Event error: {event_error}; restore error: {restore_error}"
                    ) from restore_error
                raise RuntimeError(
                    "Event recording failed; previous workbench content "
                    "was restored. The preserved snapshot remains available."
                ) from event_error

            return {
                "event_id": event_id,
                "artifact": filename,
                "previous_sha256": old_hash,
                "new_sha256": new_hash,
                "snapshot": str(snapshot.relative_to(root)),
            }
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)


def append_correction(
    quest_id: str,
    receipt_id: str,
    receipt: dict[str, Any],
    ledger: Path | None = None,
) -> dict[str, str]:
    """Append one new correction receipt; existing receipts are never changed."""
    if not RECEIPT_ID_RE.fullmatch(receipt_id):
        raise ValueError("Invalid correction receipt ID")

    if not isinstance(receipt, dict):
        raise ValueError("Correction receipt must be an object")

    missing = [
        field for field in CORRECTION_REQUIRED_FIELDS
        if field not in receipt or receipt[field] in (None, "", [])
    ]
    if missing:
        raise ValueError(
            "Correction receipt is missing required fields: "
            + ", ".join(missing)
        )

    if not isinstance(receipt["source_references"], list):
        raise ValueError("source_references must be a list")

    root = _quest_root(quest_id)
    corrections = _safe_child_directory(root, "corrections")

    ledger = _safe_ledger(root, ledger)
    filename = f"{receipt_id}.md"
    target = corrections / filename

    if target.exists() or target.is_symlink():
        raise FileExistsError(
            f"Correction receipt already exists; it will not be overwritten: {filename}"
        )

    recorded_on = datetime.now(timezone.utc).date().isoformat()
    lines = [
        f"# Correction Receipt: {receipt_id}",
        "",
        f"- **Date:** {recorded_on}",
        f"- **Author:** {receipt['author']}",
        f"- **Review / approval status:** {receipt['review_status']}",
        f"- **Affected artifact:** {receipt['affected_artifact']}",
        "",
        "## Prior wording or state",
        str(receipt["prior_state"]),
        "",
        "## Specific defect",
        str(receipt["defect"]),
        "",
        "## Supporting source references",
    ]
    lines.extend(f"- {item}" for item in receipt["source_references"])
    lines.extend([
        "",
        "## Proposed replacement or disposition",
        str(receipt["proposed_disposition"]),
        "",
        "## Uncertainty",
        str(receipt["uncertainty"]),
        "",
        "## Authority boundary",
        "This receipt records a proposed or completed correction to research. "
        "It does not authorize changes to public conclusions or protected systems.",
        "",
    ])
    if receipt.get("supersedes"):
        lines.extend([
            "## Supersedes",
            str(receipt["supersedes"]),
            "",
        ])

    content = "\n".join(lines).encode("utf-8")
    lock_path = root / "quest_workbench_writer.lock"

    with lock_path.open("a", encoding="utf-8") as lock_handle:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            # Recheck the directory while holding the writer lock.
            corrections = _safe_child_directory(root, "corrections")
            target = corrections / filename

            # Exclusive creation makes correction receipts append-only.
            _write_new_file(target, content)
            try:
                event_id = _record_event(
                    quest_id,
                    ledger,
                    "QUEST_CORRECTION_RECEIPT_ADDED",
                    f"Stewie added correction receipt {filename}.",
                    {
                        "receipt": f"corrections/{filename}",
                        "affected_artifact": str(receipt["affected_artifact"]),
                        "review_status": str(receipt["review_status"]),
                        "supersedes": receipt.get("supersedes"),
                        "evidence_promotion": False,
                        "public_material_changed": False,
                    },
                )
            except Exception as exc:
                # Never delete a receipt to conceal an event-recording failure.
                raise RuntimeError(
                    f"Correction receipt {filename} was created, but its "
                    "Quest event could not be recorded. Do not recreate it; "
                    "the receipt remains preserved."
                ) from exc

            return {
                "event_id": event_id,
                "receipt": f"corrections/{filename}",
            }
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
