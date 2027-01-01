"""Proposal-only orchestration for a single Stewie research session."""

from __future__ import annotations

from agents.Public_Steward.contextualizer import contextualize
from agents.Public_Steward.interpretation_bridge import build_bridge_report
from tools.research_control import interpretation_events as event_store


def run_research_session(
    context,
    question,
    model_client,
    interpretation_history,
    root=None,
):
    """Run contextualization and comparison using only supplied inputs."""

    if not isinstance(interpretation_history, list):
        raise ValueError("Interpretation history must be an explicitly supplied list.")

    # Fail before any model call if the supplied history is invalid.
    event_store._validate_history(interpretation_history)

    contextualizer_result = contextualize(
        context,
        question,
        model_client,
        root=root,
    )

    interpretation_report = build_bridge_report(
        contextualizer_result,
        interpretation_history,
    )

    return {
        "status": "RESEARCH_SESSION_PROPOSAL_ONLY",
        "mode": "READ_ONLY",
        "quest_id": contextualizer_result["quest_id"],
        "question": contextualizer_result["question"],
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "contextualizer_result": contextualizer_result,
        "interpretation_report": interpretation_report,
        "permissions": {
            "read_supplied_context": True,
            "read_supplied_interpretation_history": True,
            "load_default_ledger": False,
            "create_interpretation_ids": False,
            "append_interpretation_events": False,
            "write_quest_documents": False,
            "execute_searches": False,
            "alter_evidence": False,
            "promote_claims": False,
            "external_actions": False,
        },
    }
