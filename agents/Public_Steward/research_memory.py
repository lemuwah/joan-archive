"""Controlled recording of Stewie's research decisions and learning."""

from __future__ import annotations

from tools.research_control import quest_workbench_writer


ENTRY_DESTINATIONS = {
    "THINKING": "thinks.md",
    "LEARNING": "learning.md",
}

NON_EVIDENTIARY_STATUSES = {
    "AI_PROPOSAL",
    "UNRESOLVED",
    "UNKNOWN",
}


def record_research_memory(
    quest_id: str,
    entry_type: str,
    epistemic_status: str,
    body: str,
    rationale: str,
    source_references: list[str] | None = None,
    ledger=None,
) -> dict[str, str]:
    """Record an explicit research decision or learning entry.

    This component records supplied outcomes. It does not evaluate sources,
    infer epistemic status, execute research, or promote evidence.
    """
    if entry_type not in ENTRY_DESTINATIONS:
        raise ValueError(
            "Research memory accepts only THINKING or LEARNING entries."
        )

    if epistemic_status not in NON_EVIDENTIARY_STATUSES:
        raise ValueError(
            "Research memory accepts only non-evidentiary statuses: "
            "AI_PROPOSAL, UNRESOLVED, or UNKNOWN."
        )

    if not isinstance(body, str) or not body.strip():
        raise ValueError("Research memory body must be non-empty text.")

    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("A research-memory rationale is required.")

    return quest_workbench_writer.append_workbench(
        quest_id=quest_id,
        filename=ENTRY_DESTINATIONS[entry_type],
        entry_type=entry_type,
        epistemic_status=epistemic_status,
        body=body,
        rationale=rationale,
        source_references=source_references,
        ledger=ledger,
    )
