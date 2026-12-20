from network_trace_plan import build_network_trace_plan


def test_plan_is_deterministic_and_contains_no_live_execution():
    first = build_network_trace_plan()
    second = build_network_trace_plan()

    assert first == second
    assert first
    assert all(item["status"] == "PLANNED_NOT_RUN" for item in first)
    assert all(item["human_review_required"] is True for item in first)
    assert all(item["evidence_status"] == "NOT_VERIFIED" for item in first)


def test_plan_covers_financial_trade_and_identity_questions():
    plan = build_network_trace_plan()
    families = {item["family"] for item in plan}

    assert "john_smith_financial" in families
    assert "john_smith_service" in families
    assert "smith_network_without_john" in families
    assert "named_vessel_welcome" in families
    assert "1676_potuck_peace_negotiation" in families
    assert "broader_maritime_network" in families
    assert "land_legal_transactions" in families
    assert "identity_and_name_variants" in families
    assert "joan_directed_leads" in families
    assert "burial_gravestone_trace" in families


def test_smith_only_search_does_not_require_john_to_be_named():
    plan = build_network_trace_plan()
    record = next(
        item for item in plan
        if item["family"] == "smith_network_without_john"
    )

    assert '"Richard Smith"' in record["query"]
    assert '"John Greene"' not in record["query"]
    assert "without_john" in record["family"]


def test_welcome_is_a_lead_not_the_only_assumed_vessel():
    plan = build_network_trace_plan()
    welcome = next(
        item for item in plan
        if item["family"] == "named_vessel_welcome"
    )
    broader = next(
        item for item in plan
        if item["family"] == "broader_maritime_network"
    )

    assert '"Welcome"' in welcome["query"]
    assert "only vessel" in " ".join(welcome["cautions"])
    assert broader["family"] != welcome["family"]


def test_identity_variants_are_search_targets_not_merged_people():
    plan = build_network_trace_plan()
    identity_records = [
        item for item in plan
        if item["family"] == "identity_and_name_variants"
    ]

    targets = {item["target"] for item in identity_records}
    assert "John Green" in targets
    assert "John Grene" in targets
    assert all(
        "Do not force all John Greene/Green records into one identity."
        in item["cautions"]
        for item in identity_records
    )


def test_joan_branch_preserves_the_single_confirmed_appearance_boundary():
    plan = build_network_trace_plan()
    record = next(
        item for item in plan
        if item["family"] == "joan_directed_leads"
    )

    assert '"Joan Greene"' in record["query"]
    assert any("confirmed appearance" in caution for caution in record["cautions"])
    assert record["evidence_status"] == "NOT_VERIFIED"


def test_every_query_has_a_research_purpose_and_uncertainty_notes():
    for record in build_network_trace_plan():
        assert record["query"]
        assert record["purpose"]
        assert record["hypothesis_tested"]
        assert record["cautions"]
        assert record["plan_id"].startswith("network-trace:")


def test_named_associate_network_is_separate_and_discovery_only():
    from network_trace_plan import SMITH_ASSOCIATE_TERMS

    plan = build_network_trace_plan()
    records = [
        item for item in plan
        if item["family"] == "named_local_associates"
    ]

    assert {item["target"] for item in records} == set(SMITH_ASSOCIATE_TERMS)
    assert len(records) == len(SMITH_ASSOCIATE_TERMS)
    assert len({item["plan_id"] for item in records}) == len(records)

    for item in records:
        assert item["query"]
        assert item["status"] == "PLANNED_NOT_RUN"
        assert item["human_review_required"] is True
        assert item["evidence_status"] == "NOT_VERIFIED"
        assert item["cautions"]
        assert any(
            "not evidence" in caution.lower()
            or "do not assume" in caution.lower()
            for caution in item["cautions"]
        )


def test_named_associate_network_is_required_in_plan_coverage():
    plan = build_network_trace_plan()
    families = {item["family"] for item in plan}

    assert "named_local_associates" in families


def test_1676_peace_negotiation_is_a_cautious_discovery_lead():
    plan = build_network_trace_plan()
    record = next(
        item for item in plan
        if item["family"] == "1676_potuck_peace_negotiation"
    )

    assert "Welcome" in record["query"]
    assert "Richard Smith" in record["query"]
    assert "Potuck" in record["query"]
    assert "Potick" in record["query"]
    assert "not an established finding" in " ".join(record["cautions"])
    assert record["status"] == "PLANNED_NOT_RUN"
    assert record["human_review_required"] is True
    assert record["evidence_status"] == "NOT_VERIFIED"


def test_burial_route_preserves_identity_and_relocation_uncertainty():
    plan = build_network_trace_plan()
    record = next(
        item for item in plan
        if item["family"] == "burial_gravestone_trace"
    )
    cautions = " ".join(record["cautions"]).lower()

    assert '"1950s"' in record["query"]
    assert '"Quidnessett"' in record["query"]
    assert "surname or quidnessett location alone" in cautions
    assert "lead to verify" in cautions
    assert record["status"] == "PLANNED_NOT_RUN"
    assert record["human_review_required"] is True
    assert record["evidence_status"] == "NOT_VERIFIED"


def test_place_relocation_route_does_not_require_a_greene_name():
    plan = build_network_trace_plan()
    record = next(
        item for item in plan
        if item["family"] == "burial_place_relocation_trace"
    )
    cautions = " ".join(record["cautions"]).lower()

    assert '"Quidnessett"' in record["query"]
    assert '"North Kingstown"' in record["query"]
    assert '"cemetery map"' in record["query"]
    assert '"1950s"' in record["query"]
    assert "does not establish that any reported relocation occurred" in cautions
    assert "does not establish that a grave or marker belonged" in cautions
    assert record["status"] == "PLANNED_NOT_RUN"
    assert record["human_review_required"] is True
    assert record["evidence_status"] == "NOT_VERIFIED"

def test_1676_name_variants_are_searched_independently():
    plan = build_network_trace_plan()
    records = [
        item for item in plan
        if item["family"] == "1676_potuck_name_variant"
    ]

    assert {item["target"].split(" + ")[0] for item in records} == {
        "Potuck",
        "Potick",
    }
    assert len(records) == 2
    assert len({item["plan_id"] for item in records}) == 2

    for item in records:
        assert item["status"] == "PLANNED_NOT_RUN"
        assert item["human_review_required"] is True
        assert item["evidence_status"] == "NOT_VERIFIED"
        assert "John Greene" not in item["query"]
        assert "Richard Smith" not in item["query"]
        assert "Welcome" not in item["query"]
        assert any(
            "not proof of a shared identity" in caution
            for caution in item["cautions"]
        )



def test_absolom_routes_keep_record_contexts_separate():
    plan = build_network_trace_plan()
    records = [
        item for item in plan
        if item["family"] == "absolom_name_and_record_trail"
    ]

    assert len(records) == 3
    assert len({item["target"] for item in records}) == 3
    assert len({item["plan_id"] for item in records}) == 3

    joined = [" ".join(item["cautions"]).lower() for item in records]
    assert all("not established aliases" in caution for caution in joined)
    assert all("separate record contexts" in caution for caution in joined)
    assert all("no result from this route establishes a connection to joan greene" in caution for caution in joined)
    assert all(item["status"] == "PLANNED_NOT_RUN" for item in records)
    assert all(item["evidence_status"] == "NOT_VERIFIED" for item in records)

    assert '"Anashuecot"' in records[0]["query"]
    assert '"John Fones"' in records[0]["query"]
    assert '"affidavit"' in records[1]["query"]
    assert '"Isaac Anthony"' in records[2]["query"]
    assert '"camp"' in records[2]["query"]


def test_absolom_route_is_required_in_plan_coverage():
    families = {item["family"] for item in build_network_trace_plan()}
    assert "absolom_name_and_record_trail" in families
