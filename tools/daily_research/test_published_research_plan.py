"""Tests for a cautious, discovery-only published-research plan."""

from published_research_plan import build_published_research_plan


def test_plan_is_deterministic_and_does_not_run_searches():
    first = build_published_research_plan()
    second = build_published_research_plan()

    assert first == second
    assert first
    assert all(item["status"] == "PLANNED_NOT_RUN" for item in first)
    assert all(item["evidence_status"] == "NOT_VERIFIED" for item in first)
    assert all(item["human_review_required"] is True for item in first)


def test_plan_covers_the_six_required_research_branches():
    families = {
        item["family"] for item in build_published_research_plan()
    }

    assert "joan_published_research" in families
    assert "john_greene_published_research" in families
    assert "richard_smith_published_research" in families
    assert "roger_williams_published_research" in families
    assert "samuel_gorton_crown_and_legal_strategy" in families
    assert "unresolved_williams_identity" in families


def test_joan_branch_preserves_the_single_confirmed_appearance_boundary():
    records = [
        item for item in build_published_research_plan()
        if item["family"] == "joan_published_research"
    ]

    assert records
    assert all(item["evidence_status"] == "NOT_VERIFIED" for item in records)
    assert all(
        any(
            "single confirmed appearance" in caution.lower()
            for caution in item["cautions"]
        )
        for item in records
    )


def test_gorton_branch_does_not_assume_which_john_greene_was_involved():
    records = [
        item for item in build_published_research_plan()
        if item["family"] == "samuel_gorton_crown_and_legal_strategy"
    ]

    assert records
    assert all(
        any(
            "identity" in caution.lower()
            and ("not established" in caution.lower()
                 or "must not be assumed" in caution.lower())
            for caution in item["cautions"]
        )
        for item in records
    )


def test_other_williams_branch_does_not_assume_roger_williams():
    records = [
        item for item in build_published_research_plan()
        if item["family"] == "unresolved_williams_identity"
    ]

    assert records
    assert all(
        any(
            "roger williams" in caution.lower()
            and ("assume" in caution.lower() or "equate" in caution.lower())
            for caution in item["cautions"]
        )
        for item in records
    )


def test_every_record_has_a_query_purpose_and_cautions():
    for item in build_published_research_plan():
        assert item["plan_id"]
        assert item["target"]
        assert item["query"]
        assert item["purpose"]
        assert item["cautions"]
        assert item["human_review_required"] is True


def test_published_research_has_audited_registry_entry():
    from pathlib import Path

    import yaml

    root = Path(__file__).resolve().parents[2]
    registry_path = root / "tools/daily_research/source_coverage.yml"
    registry = yaml.safe_load(registry_path.read_text(encoding="utf-8"))

    matches = [
        source for source in registry["sources"]
        if source["id"] == "published_historical_research"
    ]

    assert len(matches) == 1
    source = matches[0]
    assert source["coverage_state"] == "NEEDS_AUDIT"
    assert "adapter" not in source
    assert source["limitations"]
    assert any(
        "primary source" in limitation.lower()
        for limitation in source["limitations"]
    )
