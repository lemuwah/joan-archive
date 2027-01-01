"""Direct explicitly selected research routes and preserve their outcomes.

The director executes only routes supplied for execution and only through
registered repository adapters. Results remain research leads, not evidence.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from agents.Public_Steward.coordinator import ROOT
from agents.Public_Steward.research_engine import (
    ResearchRoute,
    execute_route,
    not_attempted,
)
from tools.research_control import quest_events


def _validated_quest_ledger(
    quest_id: str,
    ledger: Path,
    root: Path,
) -> tuple[Path, list[dict[str, Any]]]:
    """Validate the exact Quest ledger and its existing event history."""

    if not isinstance(quest_id, str) or not quest_events.QUEST_ID_PATTERN.fullmatch(
        quest_id
    ):
        raise ValueError("A valid explicit Quest ID is required")

    root = Path(root).absolute()

    if root.is_symlink():
        raise ValueError("The approved repository root cannot be a symlink")

    expected = (
        root / "research_queue" / "quests" / quest_id / "events.jsonl"
    )

    supplied = Path(os.path.abspath(Path(ledger)))

    # Require the exact expected path, not merely an arbitrary JSONL file.
    if supplied != expected:
        raise ValueError(
            "The ledger must be the events.jsonl file for the specified Quest"
        )

    # Reject symlinks in every Quest-specific path component.
    for component in (
        root / "research_queue",
        root / "research_queue" / "quests",
        root / "research_queue" / "quests" / quest_id,
        expected,
    ):
        if component.is_symlink():
            raise ValueError("Symlinks are not allowed in the Quest ledger path")

    if not expected.is_file():
        raise ValueError("A regular Quest event ledger is required")

    resolved = expected.resolve(strict=True)
    if resolved != expected:
        raise ValueError("The Quest ledger resolves outside its approved path")

    # This validates the ledger schema, Quest identity, event IDs and lineage.
    history = quest_events.load_history(expected, quest_id)

    if not history:
        raise ValueError("Cannot execute a route without existing Quest history")

    return expected, history


def execute_research_route(
    route: ResearchRoute,
    adapters: dict[str, Any],
    quest_id: str,
    ledger: Path,
    *,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Execute one selected route and append its actual outcome to the ledger.

    An unavailable adapter produces an explicit NOT_ATTEMPTED result.
    No search is claimed unless execute_route actually invokes an adapter.
    """

    if not isinstance(route, ResearchRoute):
        raise TypeError("route must be a ResearchRoute")

    if not isinstance(adapters, dict):
        raise TypeError("adapters must be a repository-name mapping")

    ledger, history = _validated_quest_ledger(quest_id, ledger, root)

    existing_event_ids = {event["event_id"] for event in history}
    latest_event_id = history[-1]["event_id"]

    # Validate explicit lineage before any repository adapter can run.
    if route.parent_event_id is not None:
        if route.parent_event_id not in existing_event_ids:
            raise ValueError(
                "The route parent event does not exist in this Quest history"
            )
        parent_event_id = route.parent_event_id
    else:
        parent_event_id = latest_event_id

    adapter = adapters.get(route.repository)

    if adapter is None:
        result = not_attempted(
            route,
            f"No adapter is registered for repository {route.repository!r}.",
        )
    else:
        result = execute_route(route, adapter)

    event_fields = {
        "quest_id": quest_id,
        "event_type": "RESEARCH_ROUTE_OUTCOME_RECORDED",
        "lineage_role": "QUEST_EVENT",
        "parent_event_id": parent_event_id,
        "recorded_on": result.recorded_at[:10],
        "actor": "Public Steward (Stewie)",
        "description": (
            f"Research route {result.route_id} at {result.repository} "
            f"was recorded as {result.status.value}."
        ),
        "anchor_references": [
            f"ROUTE:{result.route_id}",
            f"RUN-RESULT:{result.status.value}",
        ],
        "limitations": [
            "Catalogue results and repository responses are leads, not verified evidence.",
            "No historical claim was promoted or established by this event.",
        ],
        "details": {
            "route_result": result.to_dict(),
            "attempted": result.attempted,
            "evidence_promotion": False,
            "historical_conclusion_changed": False,
        },
    }

    event_id = quest_events.append_event_with_generated_id(
        event_fields,
        quest_id,
        ledger,
    )

    return {
        "status": result.status.value,
        "attempted": result.attempted,
        "route_result": result.to_dict(),
        "event_id": event_id,
        "parent_event_id": parent_event_id,
        "evidence_status": "NOT_EVIDENCE",
    }