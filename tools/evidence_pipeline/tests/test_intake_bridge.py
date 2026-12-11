#!/usr/bin/env python3

import pytest

from tools.evidence_pipeline.intake_bridge import (
    AI_DISCLAIMER,
    build_ai_evidence_event,
)


def source():
    return {
        "title": "RI State Archives Land Records No. 1",
        "locator": "https://example.org/record/1",
        "access_method": "DIGITAL_IMAGE",
        "repository": "RI State Archives",
        "collection": "Land Records",
        "page_or_image": "folios 259–260, image 133",
    }


def build(**overrides):
    args = {
        "evidence_id": "EVID-000901",
        "source": source(),
        "source_status": "PRIMARY_READ",
        "literal_observation": "AI reports reading the words 'Joane Greene his wife'.",
        "actor": "research-agent",
        "platform": "AI",
        "access_method": "DIGITAL_IMAGE",
    }
    args.update(overrides)
    return build_ai_evidence_event(**args)


def test_ai_evidence_is_allowed_without_human_verification():
    event = build(finding_id="FINDING-example")

    assert event["provenance"]["actor_type"] == "AI"
    assert "FINDING=FINDING-example" in event["provenance"]["session"]
    assert event["provenance"]["disclaimer"] == AI_DISCLAIMER
    assert event["source_status"] == "PRIMARY_READ"


def test_claims_are_not_inherited_from_finding():
    assert build(finding_id="FINDING-example")["claim_refs"] == []


def test_interpretation_remains_separate():
    event = build(
        literal_observation="AI reports reading the words 'Joane Greene his wife'.",
        interpretation="This may identify Joane as John's wife at the time.",
    )

    assert "may identify" not in event["literal_observation"]
    assert event["interpretation"].startswith("This may identify")


def test_ai_cannot_create_human_verified_evidence():
    with pytest.raises(ValueError, match="source_status"):
        build(source_status="PRIMARY_VERIFIED")


def test_unread_source_cannot_be_admitted_with_an_observation():
    with pytest.raises(ValueError, match="source_status"):
        build(source_status="LOCATED_UNREAD")


def test_missing_source_locator_is_rejected():
    bad_source = source()
    bad_source["locator"] = "  "

    with pytest.raises(ValueError, match="source.locator"):
        build(source=bad_source)


def test_digital_image_requires_page_or_image_anchor():
    bad_source = source()
    del bad_source["page_or_image"]

    with pytest.raises(ValueError, match="page_or_image"):
        build(source=bad_source)


def test_conflicting_access_methods_are_rejected():
    bad_source = source()
    bad_source["access_method"] = "DIGITAL_TEXT"

    with pytest.raises(ValueError, match="conflicts"):
        build(source=bad_source)


def test_invalid_access_method_is_rejected():
    with pytest.raises(ValueError, match="access_method"):
        build(access_method="MAGIC")


def test_invalid_evidence_id_is_rejected():
    with pytest.raises(ValueError, match="evidence_id"):
        build(evidence_id="not-an-evidence-id")


def test_blank_actor_or_platform_is_rejected():
    with pytest.raises(ValueError, match="actor"):
        build(actor=" ")

    with pytest.raises(ValueError, match="platform"):
        build(platform=" ")


def test_unknown_source_fields_are_rejected():
    bad_source = source()
    bad_source["human_approved"] = True

    with pytest.raises(ValueError, match="not supported"):
        build(source=bad_source)


def test_ai_work_is_not_claimed_as_human_verification():
    event = build()

    assert event["provenance"]["actor_type"] == "AI"
    assert "verification" not in event
    assert "human" not in event["provenance"]["actor"].lower()
    assert "not human verification" in event["provenance"]["disclaimer"]
