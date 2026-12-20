"""Regression tests for the Quest Migration, Mobility & Diaspora workbench."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
QUEST = ROOT / "research_queue/quests/QUEST-JOANE-GREENE-LIFE-001"
WORKBENCH = QUEST / "migration_mobility_diaspora.md"


def workbench_text():
    assert WORKBENCH.is_file(), f"Missing workbench: {WORKBENCH}"
    return WORKBENCH.read_text(encoding="utf-8")


def test_workbench_is_active_open_ended_research():
    text = workbench_text()
    assert "ACTIVE — OPEN-ENDED RESEARCH" in text
    assert "continuing research project" in text
    assert "append-only" in text


def test_joane_and_wider_ancestral_tracks_are_separate():
    text = workbench_text()
    assert "Track A — Joane Greene's life and historical context" in text
    assert "Track B — The user's wider ancestral context" in text
    assert "Keep these tracks distinct" in text


def test_workbench_does_not_presume_joanes_origins_or_identity():
    text = workbench_text()
    assert "Do not presume Joane's birthplace, ancestry, identity, origin, route" in text
    assert "A shared surname, household, employer, ship, or town is a lead—not proof" in text


def test_migration_types_and_systems_are_broadly_represented():
    text = workbench_text()
    for term in (
        "indenture",
        "servitude",
        "captivity",
        "forced movement",
        "seasonal",
        "local",
        "return journeys",
        "displacement",
    ):
        assert term.lower() in text.lower()


def test_great_migration_is_not_treated_as_a_universal_explanation():
    text = workbench_text()
    assert "The Great Migration label" in text
    assert "It is not a universal explanation" in text
    assert "Do not assume that a person came from England" in text


def test_missing_records_are_not_treated_as_proof_of_no_migration():
    text = workbench_text()
    assert "A missing passenger, servant, or migration record is not proof" in text
    assert "collection's actual coverage and survival" in text


def test_context_and_evidence_are_kept_separate():
    text = workbench_text()
    for category in (
        "DOCUMENTED",
        "CONTEXT",
        "INTERPRETATION",
        "HYPOTHESIS",
        "UNRESOLVED",
        "CONTRADICTED",
        "REVISIT",
    ):
        assert f"**{category}**" in text
    assert "does not replace the archive's source, evidence-event, relationship, claim" in text


def test_authority_and_indigenous_community_responsibilities_are_included():
    text = workbench_text()
    assert "Indigenous sovereignty" in text
    assert "whose consent was recognized or ignored" in text
    assert "Respect the authority, protocols, and knowledge governance" in text
    assert "Do not imply consultation, permission, or endorsement" in text


def test_privacy_and_external_action_boundaries_are_preserved():
    text = workbench_text()
    assert "Protect living people" in text
    assert "Do not contact people or institutions" in text
    assert "incur costs" in text
    assert "access restricted material" in text
    assert "publish sensitive information" in text


def test_workbench_connects_to_existing_quest_engines_without_replacing_them():
    text = workbench_text()
    assert "`legal_transactional_climate.md`" in text
    assert "`geography_index.md`" in text
    assert "`scribes_of_the_great_migration.md`" in text
    assert "Do not create duplicate source registries" in text


def test_quest_membership_must_remain_explicit():
    text = workbench_text()
    assert "Quest membership must still be explicit and machine-readable" in text
    assert "Never infer membership from names, filenames, folders, or keywords" in text


def test_revision_policy_preserves_prior_work_and_explains_corrections():
    text = workbench_text()
    assert "preserve the earlier wording or version" in text
    assert "Mark superseded interpretations rather than silently erasing them" in text
    assert "Explain corrections" in text


def test_research_cycle_requires_inspection_and_alternative_testing():
    text = workbench_text()
    for step in (
        "Question",
        "Discover",
        "Inspect",
        "Account",
        "Contextualize",
        "Test alternatives",
        "Record gaps",
        "Revisit",
    ):
        assert f"**{step}**" in text


def test_visuals_must_show_evidence_and_uncertainty():
    text = workbench_text()
    assert "A map or route diagram must distinguish documented locations" in text
    assert "Every visual must show its evidence basis and uncertainty" in text
