"""Read-only bridge between Contextualizer proposals and Interpretation Events.

This module compares proposals with explicitly supplied, validated history.
It never reads a default ledger, creates interpretation IDs, or writes events.
"""

from __future__ import annotations

from tools.research_control import interpretation_events as event_store


def _normalize(value: str) -> str:
    """Normalize whitespace and case for conservative exact-text comparison."""
    return " ".join(value.casefold().split())


def _string_list(value, field: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list.")

    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"{field} must contain nonblank strings.")

    return value


def _validate_inputs(
    contextualizer_result: dict,
    interpretation_history: list[dict],
) -> tuple[dict, dict[str, dict]]:
    if not isinstance(contextualizer_result, dict):
        raise ValueError("Contextualizer result must be an object.")

    if contextualizer_result.get("status") != "PROPOSED_NOT_EXECUTED":
        raise ValueError("Only unexecuted Contextualizer proposals are accepted.")

    if contextualizer_result.get("mode") != "READ_ONLY":
        raise ValueError("Contextualizer result must be READ_ONLY.")

    if contextualizer_result.get("provenance") != "AI_GENERATED_PROPOSAL":
        raise ValueError("Contextualizer provenance is not recognized.")

    if contextualizer_result.get("evidence_status") != "NOT_EVIDENCE":
        raise ValueError("Contextualizer output must remain NOT_EVIDENCE.")

    proposal = contextualizer_result.get("proposal")
    if not isinstance(proposal, dict):
        raise ValueError("Contextualizer proposal must be an object.")

    if proposal.get("sourced_context") != []:
        raise ValueError(
            "This bridge requires the current source-citation-unavailable contract."
        )

    interpretations = proposal.get("interpretations")
    if not isinstance(interpretations, list):
        raise ValueError("Proposal interpretations must be a list.")

    for index, item in enumerate(interpretations):
        if not isinstance(item, dict):
            raise ValueError(f"Interpretation {index} must be an object.")

        wording = item.get("interpretation")
        if not isinstance(wording, str) or not wording.strip():
            raise ValueError(
                f"Interpretation {index} requires nonblank wording."
            )

        for field in (
            "assumptions",
            "alternatives",
            "supporting_basis",
            "contradicting_basis",
            "context_refs",
        ):
            _string_list(item.get(field), f"interpretations[{index}].{field}")

    if not isinstance(interpretation_history, list):
        raise ValueError("Interpretation history must be an explicitly supplied list.")

    # Reuse the archive's authoritative history validator. No ledger is loaded.
    current_state = event_store._validate_history(interpretation_history)

    return proposal, current_state


def _compare_exact_match(proposed: dict, existing: dict) -> dict:
    proposed_support = {
        _normalize(item) for item in proposed["supporting_basis"]
    }
    proposed_contradictions = {
        _normalize(item) for item in proposed["contradicting_basis"]
    }
    existing_support = {
        _normalize(item) for item in existing["supporting_basis"]
    }
    existing_contradictions = {
        _normalize(item) for item in existing["contradicting_basis"]
    }

    # Compare normalized text, but retain the original supplied wording.
    added_support = [
        item for item in proposed["supporting_basis"]
        if _normalize(item) not in existing_support
    ]
    added_contradictions = [
        item for item in proposed["contradicting_basis"]
        if _normalize(item) not in existing_contradictions
    ]

    # The same statement may have been assigned opposite roles.
    # Deduplicate comparison warnings without changing original wording.
    cross_category_tensions = []
    seen_tensions = set()

    for proposed_items, existing_items, proposed_role, existing_role in (
        (
            proposed["supporting_basis"],
            existing_contradictions,
            "supporting_basis",
            "contradicting_basis",
        ),
        (
            proposed["contradicting_basis"],
            existing_support,
            "contradicting_basis",
            "supporting_basis",
        ),
    ):
        for item in proposed_items:
            normalized = _normalize(item)
            tension_key = (normalized, proposed_role, existing_role)

            if normalized in existing_items and tension_key not in seen_tensions:
                cross_category_tensions.append({
                    "statement": item,
                    "proposed_role": proposed_role,
                    "existing_role": existing_role,
                })
                seen_tensions.add(tension_key)

    if not added_support and not added_contradictions:
        classification = "POSSIBLE_EXISTING_NO_CHANGE"
        explanation = (
            "The wording matches exactly and no new basis statements were identified."
        )
    elif added_contradictions and added_support:
        classification = "POSSIBLE_REVISION_WITH_MIXED_MATERIAL"
        explanation = (
            "The wording matches, but the proposal adds both supporting "
            "and contradicting basis statements."
        )
    elif added_contradictions:
        classification = "POSSIBLE_CONFLICT_OR_REVISION"
        explanation = (
            "The wording matches, and the proposal adds contradicting basis "
            "statements that warrant examination."
        )
    else:
        classification = "POSSIBLE_REVISION"
        explanation = (
            "The wording matches, and the proposal adds supporting basis "
            "statements that warrant examination."
        )

    review_flags = []
    if cross_category_tensions:
        review_flags.append("CROSS_CATEGORY_TENSION")
        explanation += (
            " At least one statement appears as supporting material in one "
            "assessment and contradicting material in the other. This requires "
            "human or further source review; neither role is treated as correct."
        )

    return {
        "classification": classification,
        "existing_interpretation_id": existing["interpretation_id"],
        "existing_latest_event_id": existing["event_id"],
        "existing_status": existing["new_status"],
        "added_supporting_basis": added_support,
        "added_contradicting_basis": added_contradictions,
        "cross_category_tensions": cross_category_tensions,
        "review_required": bool(review_flags),
        "review_flags": review_flags,
        "explanation": explanation,
    }


def build_bridge_report(
    contextualizer_result: dict,
    interpretation_history: list[dict],
) -> dict:
    """Compare a Contextualizer proposal with supplied history without writing."""
    proposal, current_state = _validate_inputs(
        contextualizer_result,
        interpretation_history,
    )

    existing_by_wording: dict[str, list[dict]] = {}
    for event in current_state.values():
        key = _normalize(event["interpretation"])
        existing_by_wording.setdefault(key, []).append(event)

    comparisons = []

    for index, proposed in enumerate(proposal["interpretations"]):
        key = _normalize(proposed["interpretation"])
        matches = existing_by_wording.get(key, [])

        if len(matches) == 1:
            comparison = _compare_exact_match(proposed, matches[0])
        elif len(matches) > 1:
            comparison = {
                "classification": "AMBIGUOUS_EXACT_MATCH",
                "possible_interpretation_ids": sorted(
                    item["interpretation_id"] for item in matches
                ),
                "explanation": (
                    "More than one current interpretation has identical "
                    "normalized wording. No match was selected."
                ),
            }
        else:
            comparison = {
                "classification": "UNLINKED_CANDIDATE",
                "existing_interpretation_id": None,
                "explanation": (
                    "No exact wording match exists in the supplied history. "
                    "No permanent interpretation identity was assigned."
                ),
            }

        comparisons.append({
            "proposal_index": index,
            "interpretation": proposed["interpretation"],
            "context_refs": list(proposed["context_refs"]),
            "proposed_supporting_basis": list(proposed["supporting_basis"]),
            "proposed_contradicting_basis": list(
                proposed["contradicting_basis"]
            ),
            "alternatives": list(proposed["alternatives"]),
            "assumptions": list(proposed["assumptions"]),
            "contextualizer_status": proposed["status"],
            **comparison,
        })

    return {
        "status": "BRIDGE_PROPOSAL_ONLY",
        "mode": "READ_ONLY",
        "quest_id": contextualizer_result.get("quest_id"),
        "question": contextualizer_result.get("question"),
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "history_event_count": len(interpretation_history),
        "comparisons": comparisons,
        "permissions": {
            "read_provided_history": True,
            "load_default_ledger": False,
            "create_interpretation_ids": False,
            "append_interpretation_events": False,
            "alter_evidence": False,
            "promote_claims": False,
        },
    }
