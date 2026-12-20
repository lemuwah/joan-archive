"""Guard the research-source coverage registry against false coverage claims."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "tools/daily_research/source_coverage.yml"

VALID_STATES = {
    "AUTOMATED_ROUTE_EXISTS",
    "MANUAL_WORKFLOW",
    "NOT_INTEGRATED",
    "NEEDS_AUDIT",
}


def load_registry():
    data = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert isinstance(data.get("sources"), list)
    return data


def test_source_ids_are_unique_and_states_are_valid():
    sources = load_registry()["sources"]
    ids = [source["id"] for source in sources]

    assert len(ids) == len(set(ids)), "Duplicate source ID in coverage registry"

    for source in sources:
        assert source.get("name")
        assert source.get("scope")
        assert source.get("coverage_state") in VALID_STATES
        assert source.get("limitations"), source["id"]


def test_automated_routes_point_to_existing_files():
    sources = load_registry()["sources"]

    for source in sources:
        if source["coverage_state"] != "AUTOMATED_ROUTE_EXISTS":
            continue

        adapter = source.get("adapter")
        assert adapter, f"{source['id']} claims automation but has no adapter"
        assert (ROOT / adapter).is_file(), (
            f"{source['id']} adapter does not exist: {adapter}"
        )

        additional_route = source.get("additional_route")
        if additional_route:
            assert (ROOT / additional_route).is_file(), (
                f"{source['id']} additional route does not exist: "
                f"{additional_route}"
            )


def test_manual_workflows_point_to_existing_documentation():
    sources = load_registry()["sources"]

    for source in sources:
        if source["coverage_state"] != "MANUAL_WORKFLOW":
            continue

        workflow = source.get("workflow")
        assert workflow, f"{source['id']} claims a manual workflow but has no guide"
        assert (ROOT / workflow).is_file(), (
            f"{source['id']} workflow documentation does not exist: {workflow}"
        )


def test_familysearch_is_not_misrepresented_as_automated():
    sources = {
        source["id"]: source
        for source in load_registry()["sources"]
    }

    familysearch = sources["familysearch_north_kingstown_land_images"]
    assert familysearch["coverage_state"] == "MANUAL_WORKFLOW"
    assert "adapter" not in familysearch


def test_burial_research_is_not_misrepresented_as_integrated():
    sources = {
        source["id"]: source
        for source in load_registry()["sources"]
    }

    burial = sources["quidnessett_burial_and_gravestone_records"]
    assert burial["coverage_state"] == "NOT_INTEGRATED"
    assert "adapter" not in burial


def test_financial_route_does_not_claim_exhaustive_coverage():
    sources = {
        source["id"]: source
        for source in load_registry()["sources"]
    }

    financial = sources["financial_and_maritime_network"]
    assert financial["coverage_state"] == "AUTOMATED_ROUTE_EXISTS"
    assert "exhaustive" in " ".join(financial["limitations"]).lower()
