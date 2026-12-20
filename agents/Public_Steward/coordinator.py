#!/usr/bin/env python3
"""Read-only coordinator for the Joane Greene Life and Ancestral Context Quest."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.research_control.quest_events import load_history_from_bytes


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEST = "QUEST-JOANE-GREENE-LIFE-001"

GOVERNING_FILES = (
    "theory/three_laws.md",
    "AGENT_GUARDRAILS.md",
    "methodology/Epistemology.md",
    "methodology/agent_orientation.md",
    "methodology/integrity_framework.md",
    "agents/Public_Steward/CONSTITUTION.md",
    "agents/Public_Steward/README.md",
    "agents/Public_Steward/source_playground.md",
    "research_control/QUEST_CONTRACT.md",
    "research_queue/public_steward/MISSION_001_WHO_WAS_JOANE.md",
)

REFERENCE_FILES = (
    "theory/source_spine.md",
)

def discover_quest_files(quest_dir: Path) -> list[Path]:
    """Discover current top-level Quest documents, excluding backups."""
    return sorted(
        path for path in quest_dir.glob("*.md")
        if not path.name.endswith(".bak")
        and ".pre-" not in path.name
    )


def read_snapshot(path: Path, root: Path = ROOT) -> dict:
    """Read a file and preserve its exact content fingerprint."""
    root = Path(root).resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Required research document missing: {path}")

    content = path.read_text(encoding="utf-8")
    return {
        "path": str(path.resolve().relative_to(root)),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "content": content,
    }


def build_context(
    root: Path = ROOT,
    quest_id: str = DEFAULT_QUEST,
) -> dict:
    """Gather a read-only, auditable snapshot of the current Quest."""
    root = Path(root).resolve()
    quest_dir = root / "research_queue" / "quests" / quest_id

    if not quest_dir.is_dir():
        raise FileNotFoundError(f"Quest workspace missing: {quest_dir}")

    documents = [
        read_snapshot(root / relative_path, root)
        for relative_path in GOVERNING_FILES
    ]

    quest_documents = [
        read_snapshot(path, root)
        for path in discover_quest_files(quest_dir)
    ]

    ledger = quest_dir / "events.jsonl"
    if not ledger.is_file():
        raise ValueError(f"Quest ledger does not exist: {ledger}")

    ledger_bytes = ledger.read_bytes()
    history = load_history_from_bytes(
        ledger_bytes,
        quest_id,
        ledger_label=str(ledger),
    )
    history_content = json.dumps(
        history,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )

    return {
        "coordinator": "Stewie Read-Only Quest Coordinator",
        "mode": "READ_ONLY",
        "quest_id": quest_id,
        "governing_documents": documents,
        "reference_documents": [
            read_snapshot(root / relative_path, root)
            for relative_path in REFERENCE_FILES
        ],
        "quest_documents": quest_documents,
        "event_history": {
            "ledger_path": str(ledger.relative_to(root)),
            "ledger_sha256": hashlib.sha256(ledger_bytes).hexdigest(),
            "history_sha256": hashlib.sha256(
                history_content.encode("utf-8")
            ).hexdigest(),
            "event_count": len(history),
            "latest_event_id": history[-1]["event_id"],
            "events": history,
        },
        "permissions": {
            "read_research_material": True,
            "prepare_research_plans": True,
            "write_quest_documents": False,
            "enroll_targets": False,
            "promote_evidence": False,
            "external_actions": False,
            "modify_governing_documents": False,
        },
        "instruction": (
            "Use the supplied current documents and Quest history. "
            "Distinguish documentary observations, interpretations, "
            "research leads, and unknowns. Follow records and relevant "
            "trails rather than predetermined identity or origin models. "
            "Flag conflicts between governing instructions and the "
            "approved research direction. Do not silently resolve them. "
            "Do not treat a research connection as proof."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quest-id", default=DEFAULT_QUEST)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        context = build_context(quest_id=args.quest_id)
        rendered = json.dumps(context, ensure_ascii=False, indent=2)

        if args.output:
            raise ValueError(
                "Writing output is not enabled in this read-only first version."
            )

        print(rendered)
        return 0

    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"REFUSING: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
