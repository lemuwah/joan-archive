"""Regression tests for the Quest Missing Joane research initiative."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
QUEST = ROOT / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001"
NEXT = QUEST / "next.md"


def initiative_text():
    assert NEXT.is_file(), f"Missing Quest research plan: {NEXT}"
    return NEXT.read_text(encoding="utf-8")


def test_missing_joane_initiative_remains_open_and_question_led():
    text = initiative_text()
    assert "Initiative: The Missing Joane Question" in text
    assert "OPEN — ongoing independent research" in text
    assert "Why might Joane not appear in a particular record?" in text
    assert "Where else might she appear, directly or indirectly?" in text


def test_documentary_silence_requires_coverage_and_survival_review():
    text = initiative_text()
    assert "purpose, coverage, creation, survival, cataloging, and accessibility" in text
    assert "A failed search is not proof of absence." in text
    assert "Never turn an unsearched or inaccessible collection into a negative finding." in text


def test_research_tests_alternatives_without_presuming_identity_or_motive():
    text = initiative_text()
    assert "Seek disconfirming evidence." in text
    assert "Do not presume Indigenous identity, deliberate suppression" in text
    assert "association distinct from kinship, identity, ancestry, and allegiance" in text


def test_existing_research_leads_remain_connected():
    text = initiative_text()
    for lead in (
        "Lead A — Geographic names, boundaries, and place variants",
        "Lead B — Scribes and record creation",
        "Lead C — Legacy legal-danger framework reassessment",
        "Lead D — Documentary coverage and survival audit",
    ):
        assert lead in text


def test_legacy_resources_are_reassessed_not_automatically_verified():
    text = initiative_text()
    assert "`research/geography_index.md`" in text
    assert "`research/scribes_of_the_great_migration.md`" in text
    assert "`research/legal_danger_framework.md`" in text
    assert "Do not inherit the document's former verification label" in text


def test_research_remains_connected_to_existing_evidence_systems():
    text = initiative_text()
    assert "Migration, Mobility & Diaspora" in text
    assert "Legal & Transactional Climate" in text
    assert "Source Playground" in text
    assert "must not create duplicate source registries or bypass the existing evidence and review systems" in text
