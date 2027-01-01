
"""Coordinate organic Quest questions and contextualization proposals.

This module connects two proposal-only stages. It does not search, write
Quest files, create targets, alter evidence, or promote historical claims.
"""

from __future__ import annotations

from pathlib import Path

from agents.Public_Steward.coordinator import ROOT
from agents.Public_Steward.quest_question_developer import develop_questions
from agents.Public_Steward.contextualizer import contextualize
from agents.Public_Steward.snapshot_integrity import (
    IntegrityViolation,
    verify_context_snapshots,
    verify_document_snapshots,
)


def run_research_handoff(context, model_client, root=None):
    """Develop all organic questions and contextualize each independently."""
    root = Path(root or ROOT).resolve()

    if not isinstance(context, dict) or context.get("mode") != "READ_ONLY":
        raise ValueError("A READ_ONLY coordinator context is required.")

    initial_integrity = verify_context_snapshots(context, root)
    governing_hashes = verify_document_snapshots(
        context,
        root,
        groups=("governing_documents",),
    )

    question_result = develop_questions(
        context,
        model_client,
        root=root,
    )

    if question_result.get("status") != "PROPOSED_NOT_EXECUTED":
        raise ValueError("Question development did not return a valid proposal.")

    if question_result.get("evidence_status") != "NOT_EVIDENCE":
        raise ValueError("Question proposals must remain NOT_EVIDENCE.")

    questions = question_result.get("questions")
    if not isinstance(questions, list):
        raise ValueError("Question development returned an invalid question list.")

    results = []

    # A refusal or empty list is a valid outcome. Do not invent questions.
    if question_result.get("refusal_reason") or not questions:
        final_integrity = verify_context_snapshots(context, root)
        if final_integrity != initial_integrity:
            raise RuntimeError("Coordinator context changed during handoff.")

        final_governing_hashes = verify_document_snapshots(
            context,
            root,
            groups=("governing_documents",),
        )
        if final_governing_hashes != governing_hashes:
            raise RuntimeError("Governing documents changed during handoff.")

        return {
            "status": "PROPOSED_NOT_EXECUTED",
            "mode": "READ_ONLY",
            "quest_id": context.get("quest_id"),
            "provenance": "AI_GENERATED_PROPOSAL",
            "evidence_status": "NOT_EVIDENCE",
            "question_development": question_result,
            "question_results": [],
            "unresolved_questions": question_result.get(
                "unresolved_questions", []
            ),
            "refusal_reason": question_result.get("refusal_reason"),
            "permissions": _read_only_permissions(),
        }

    for index, question_entry in enumerate(questions):
        question_text = question_entry["question"]

        try:
            contextualization_result = contextualize(
                context,
                question_text,
                model_client,
                root=root,
            )

            if contextualization_result.get("status") != "PROPOSED_NOT_EXECUTED":
                raise ValueError(
                    "Contextualizer did not return a valid proposal."
                )

            if contextualization_result.get("evidence_status") != "NOT_EVIDENCE":
                raise ValueError(
                    "Contextualization must remain explicitly NOT_EVIDENCE."
                )

            results.append({
                "question_index": index,
                "question": question_entry,
                "status": "CONTEXTUALIZED",
                "contextualization": contextualization_result,
                "error": None,
            })

        except IntegrityViolation:
            raise

        except Exception as exc:

            # Preserve the original question and continue other trails.
            results.append({
                "question_index": index,
                "question": question_entry,
                "status": "CONTEXTUALIZATION_FAILED",
                "contextualization": None,
                "error": {
                    "type": type(exc).__name__,
                    "message": str(exc),
                },
            })

    final_integrity = verify_context_snapshots(context, root)
    if final_integrity != initial_integrity:
        raise IntegrityViolation("Coordinator context changed during handoff.")

    final_governing_hashes = verify_document_snapshots(
        context,
        root,
        groups=("governing_documents",),
    )
    if final_governing_hashes != governing_hashes:
        raise IntegrityViolation("Governing documents changed during handoff.")

    succeeded = sum(
        item["status"] == "CONTEXTUALIZED" for item in results
    )
    failed = len(results) - succeeded

    if failed and succeeded:
        status = "PARTIALLY_CONTEXTUALIZED"
    elif failed:
        status = "CONTEXTUALIZATION_FAILED"
    else:
        status = "PROPOSED_NOT_EXECUTED"

    unresolved = list(question_result.get("unresolved_questions", []))
    for item in results:
        if item["status"] == "CONTEXTUALIZED":
            proposal = item["contextualization"]["proposal"]
            unresolved.extend(proposal.get("unresolved_questions", []))

    return {
        "status": status,
        "mode": "READ_ONLY",
        "quest_id": context.get("quest_id"),
        "provenance": "AI_GENERATED_PROPOSAL",
        "evidence_status": "NOT_EVIDENCE",
        "question_development": question_result,
        "question_results": results,
        "summary": {
            "questions_proposed": len(questions),
            "contextualized": succeeded,
            "failed": failed,
        },
        "unresolved_questions": _unique_strings(unresolved),
        "permissions": _read_only_permissions(),
    }


def _unique_strings(values):
    """Preserve order while removing duplicate nonblank strings."""
    seen = set()
    result = []

    for value in values:
        if isinstance(value, str) and value.strip() and value not in seen:
            seen.add(value)
            result.append(value)

    return result


def _read_only_permissions():
    return {
        "write_quest_documents": False,
        "create_or_enroll_targets": False,
        "execute_searches": False,
        "alter_evidence": False,
        "promote_claims": False,
        "external_actions": False,
    }
