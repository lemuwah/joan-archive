"""Shared, read-only validation helpers for search execution publication audits."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def valid_event_id(value: Any) -> bool:
    """Execution event IDs must be non-empty strings."""
    return isinstance(value, str) and bool(value.strip())


def event_matches(
    event: dict,
    *,
    target_id: Any,
    run_id: Any,
) -> bool:
    """Return whether an event identifies this target and execution run."""
    scope = event.get("search_scope")
    return (
        event.get("action") == "SEARCH_TARGET_EXECUTED"
        and event.get("target") == target_id
        and isinstance(scope, dict)
        and scope.get("run_id") == run_id
    )


def matching_execution_events(
    events: list,
    *,
    target_id: Any,
    run_id: Any,
) -> list:
    """Match event dictionaries or (line_number, event) pairs."""
    matches = []
    for item in events:
        event = item[1] if isinstance(item, tuple) else item
        if isinstance(event, dict) and event_matches(
            event, target_id=target_id, run_id=run_id
        ):
            matches.append(item)
    return matches


def evidence_path_matches(
    event_evidence: Any,
    result_path: Path,
) -> bool:
    """Compare an event's evidence path to the result artifact path safely."""
    try:
        return (
            bool(event_evidence)
            and Path(event_evidence).resolve() == Path(result_path).resolve()
        )
    except (OSError, RuntimeError, TypeError, ValueError):
        return False
