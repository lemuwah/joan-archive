#!/usr/bin/env python3
"""
AI-first Evidence Intake Bridge.

Records AI-attributed source observations without requiring prior human
verification. The authoritative append writer remains responsible for
schema validation, duplicate IDs, locking, and authority restrictions.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from research_control.tools.append_event import append_record


AI_DISCLAIMER = (
    "AI-GENERATED RESEARCH RECORD: this evidence event records work performed "
    "or reported by an AI system. It is not human verification, is not "
    "independent corroboration, and does not by itself establish historical truth."
)

ALLOWED_SOURCE_STATUSES = {
    "READ",
    "PRIMARY_READ",
    "SECONDARY_ONLY",
    "SOURCE_MISMATCH",
    "CONFLICT",
}

ALLOWED_ACCESS_METHODS = {
    "DIGITAL_IMAGE",
    "DIGITAL_TEXT",
    "PHYSICAL",
    "SECONDARY_REFERENCE",
    "AI_TRANSCRIPTION",
    "OTHER",
}

SOURCE_FIELDS = {
    "title",
    "locator",
    "repository",
    "collection",
    "page_or_image",
    "access_method",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def validate_ai_intake(
    *,
    evidence_id: str,
    source: dict[str, Any],
    source_status: str,
    literal_observation: str,
    actor: str,
    platform: str,
    access_method: str,
    finding_id: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize the inputs required for AI Evidence Event intake."""

    if not isinstance(evidence_id, str) or not re.fullmatch(
        r"EVID-[0-9]{6}", evidence_id
    ):
        raise ValueError("evidence_id must match EVID-######")

    if not isinstance(source, dict):
        raise ValueError("source must be an object")

    unknown = set(source) - SOURCE_FIELDS
    if unknown:
        raise ValueError(
            "source contains fields not supported by the Evidence Event schema: "
            + ", ".join(sorted(unknown))
        )

    normalized_source = dict(source)
    normalized_source["title"] = _required_text(
        normalized_source.get("title"), "source.title"
    )
    normalized_source["locator"] = _required_text(
        normalized_source.get("locator"), "source.locator"
    )

    supplied_method = normalized_source.get("access_method")
    if supplied_method is not None and supplied_method != access_method:
        raise ValueError(
            "access_method conflicts with source.access_method"
        )

    if access_method not in ALLOWED_ACCESS_METHODS:
        raise ValueError(f"unsupported access_method: {access_method!r}")

    normalized_source["access_method"] = access_method

    for field in ("repository", "collection", "page_or_image"):
        if field in normalized_source:
            normalized_source[field] = _required_text(
                normalized_source[field], f"source.{field}"
            )

    if access_method == "DIGITAL_IMAGE" and not normalized_source.get(
        "page_or_image"
    ):
        raise ValueError(
            "source.page_or_image is required for DIGITAL_IMAGE intake"
        )

    if source_status not in ALLOWED_SOURCE_STATUSES:
        raise ValueError(
            f"source_status is not eligible for AI observation intake: "
            f"{source_status!r}"
        )

    observation = _required_text(
        literal_observation, "literal_observation"
    )
    actor = _required_text(actor, "actor")
    platform = _required_text(platform, "platform")

    if finding_id is not None:
        finding_id = _required_text(finding_id, "finding_id")

    return {
        "source": normalized_source,
        "literal_observation": observation,
        "actor": actor,
        "platform": platform,
        "finding_id": finding_id,
    }


def build_ai_evidence_event(
    *,
    evidence_id: str,
    source: dict[str, Any],
    source_status: str,
    literal_observation: str,
    actor: str,
    platform: str,
    access_method: str,
    finding_id: str | None = None,
    transcription: str | None = None,
    interpretation: str | None = None,
    session: str | None = None,
) -> dict[str, Any]:
    """
    Build an AI-generated Evidence Event.

    The observation is an AI-reported reading of an identified source.
    It is not independently verified. Interpretation and transcription
    remain separate fields. Claims are never inherited from findings.
    """

    checked = validate_ai_intake(
        evidence_id=evidence_id,
        source=source,
        source_status=source_status,
        literal_observation=literal_observation,
        actor=actor,
        platform=platform,
        access_method=access_method,
        finding_id=finding_id,
    )

    if transcription is not None:
        transcription = _required_text(transcription, "transcription")

    if interpretation is not None:
        interpretation = _required_text(interpretation, "interpretation")

    provenance_session = session or "AI-EVIDENCE-INTAKE"
    if finding_id:
        provenance_session += f";FINDING={finding_id}"

    event: dict[str, Any] = {
        "evidence_id": evidence_id,
        "timestamp": utc_now(),
        "source": checked["source"],
        "source_status": source_status,
        "literal_observation": checked["literal_observation"],
        "claim_refs": [],
        "provenance": {
            "actor_type": "AI",
            "actor": checked["actor"],
            "platform": checked["platform"],
            "recorded_at": utc_now(),
            "session": provenance_session,
            "disclaimer": AI_DISCLAIMER,
        },
    }

    if transcription is not None:
        event["transcription"] = transcription

    if interpretation is not None:
        event["interpretation"] = interpretation

    return event


def intake_ai_evidence(
    *,
    evidence_id: str,
    source: dict[str, Any],
    source_status: str,
    literal_observation: str,
    actor: str,
    platform: str,
    access_method: str,
    finding_id: str | None = None,
    transcription: str | None = None,
    interpretation: str | None = None,
    session: str | None = None,
) -> dict[str, Any]:
    """Append one validated AI Evidence Event through the authoritative writer."""

    event = build_ai_evidence_event(
        evidence_id=evidence_id,
        source=source,
        source_status=source_status,
        literal_observation=literal_observation,
        actor=actor,
        platform=platform,
        access_method=access_method,
        finding_id=finding_id,
        transcription=transcription,
        interpretation=interpretation,
        session=session,
    )

    append_record("evidence", event)
    return event
