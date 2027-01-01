"""Quest-scoped orchestration for Stewie's continuing research cycle."""

from __future__ import annotations

import datetime as dt
import hashlib
import uuid
from pathlib import Path

from agents.Public_Steward.coordinator import ROOT, build_context
from agents.Public_Steward.quest_research_handoff import run_research_handoff
from tools.research_control import quest_events


def _context_fingerprints(context: dict) -> list[dict]:
    """Capture the source paths and hashes used to begin this cycle."""
    fingerprints = []

    for group in (
        "governing_documents",
        "research_knowledge_documents",
        "mission_documents",
        "correction_receipts",
        "reference_documents",
        "quest_documents",
    ):
        for document in context.get(group, []):
            fingerprints.append({
                "group": group,
                "path": document["path"],
                "sha256": document["sha256"],
            })

    return fingerprints


def start_research_cycle(
    context: dict,
    root: Path = ROOT,
) -> dict:
    """Record a new cycle against an unchanged, explicitly scoped Quest.

    This first increment records the cycle start only. It does not search,
    inspect sources, revise workbenches, or promote evidence.
    """
    if not isinstance(context, dict):
        raise ValueError("Quest context must be an object.")

    if context.get("mode") != "READ_ONLY":
        raise ValueError("Cycle startup requires READ_ONLY Quest context.")

    quest_id = context.get("quest_id")
    if (
        not isinstance(quest_id, str)
        or not quest_events.QUEST_ID_PATTERN.fullmatch(quest_id)
    ):
        raise ValueError("Invalid or missing Quest ID.")

    event_history = context.get("event_history")
    if not isinstance(event_history, dict):
        raise ValueError("Quest event history is missing.")

    events = event_history.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("Quest event history must not be empty.")

    latest_event_id = event_history.get("latest_event_id")
    if latest_event_id != events[-1].get("event_id"):
        raise ValueError("Quest context has an inconsistent latest event ID.")

    expected_ledger_path = (
        Path("research_queue") / "quests" / quest_id / "events.jsonl"
    )

    if event_history.get("ledger_path") != str(expected_ledger_path):
        raise ValueError("Quest ledger path does not match the explicit Quest.")

    root = Path(root).resolve()
    ledger = root / expected_ledger_path

    if ledger.is_symlink() or not ledger.is_file():
        raise ValueError("Quest ledger is missing or is a symbolic link.")

    try:
        ledger.resolve(strict=True).relative_to(root)
    except (OSError, ValueError) as exc:
        raise ValueError("Quest ledger resolves outside the repository.") from exc

    ledger_bytes = ledger.read_bytes()
    current_hash = hashlib.sha256(ledger_bytes).hexdigest()

    if current_hash != event_history.get("ledger_sha256"):
        raise ValueError(
            "Quest ledger changed after context creation; rebuild the context."
        )

    current_history = quest_events.load_history_from_bytes(
        ledger_bytes,
        quest_id,
        ledger_label=str(ledger),
    )

    if (
        not current_history
        or current_history[-1]["event_id"] != latest_event_id
        or len(current_history) != event_history.get("event_count")
    ):
        raise ValueError("Quest event history no longer matches its snapshot.")

    run_id = f"RUN-{uuid.uuid4().hex}"

    event_fields = {
        "quest_id": quest_id,
        "event_type": "RESEARCH_CYCLE_STARTED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": latest_event_id,
        "recorded_on": dt.datetime.now(dt.timezone.utc).date().isoformat(),
        "actor": "Public Steward (Stewie)",
        "description": (
            "A new Quest-scoped research cycle was started from a verified "
            "snapshot of the current Quest context."
        ),
        "anchor_references": [
            f"RUN:{run_id}",
            f"EVENT:{latest_event_id}",
        ],
        "limitations": [
            "Cycle startup only; no public searches were executed.",
            "No source was inspected or promoted to evidence.",
            "No Quest workbench was modified.",
        ],
        "details": {
            "run_id": run_id,
            "status": "STARTED",
            "starting_event_id": latest_event_id,
            "starting_ledger_sha256": current_hash,
            "context_fingerprints": _context_fingerprints(context),
        },
    }

    event_id = quest_events.append_event_with_generated_id(
        event_fields,
        quest_id,
        ledger,
    )

    return {
        "status": "CYCLE_STARTED",
        "quest_id": quest_id,
        "run_id": run_id,
        "event_id": event_id,
        "parent_event_id": latest_event_id,
        "ledger": str(expected_ledger_path),
        "permissions": {
            "read_quest_context": True,
            "execute_public_searches": False,
            "inspect_sources": False,
            "write_quest_documents": False,
            "alter_evidence": False,
            "promote_claims": False,
            "external_actions": False,
        },
    }

def continue_quest(
    context: dict,
    model_client,
    root: Path = ROOT,
) -> dict:
    """Start a Quest cycle, then develop and contextualize research questions."""
    root = Path(root).resolve()

    started = start_research_cycle(context, root=root)

    fresh_context = build_context(
        root=root,
        quest_id=started["quest_id"],
    )

    handoff = run_research_handoff(
        fresh_context,
        model_client,
        root=root,
    )

    return {
        **handoff,
        "cycle": {
            "run_id": started["run_id"],
            "start_event_id": started["event_id"],
            "parent_event_id": started["parent_event_id"],
            "ledger": started["ledger"],
        },
    }