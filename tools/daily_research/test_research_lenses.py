from sweep import LENSES, query_text


def test_financial_lens_covers_transactions_and_movement():
    terms = LENSES["financial_transaction_network"]
    for term in ("debt", "barter", "payment", "cargo", "sloop", "Richard Smith", "Welcome"):
        assert term in terms


def test_burial_lens_covers_graves_and_relocation():
    terms = LENSES["burial_gravestone_trace"]
    for term in ("gravestone", "headstone", "burial ground", "cemetery", "removed graves"):
        assert term in terms


def test_new_lenses_use_the_existing_quoted_query_builder():
    query = query_text("John Greene of Quidnessett", LENSES["burial_gravestone_trace"])
    assert query.startswith('"John Greene of Quidnessett"')
    assert '"gravestone"' in query
    assert '"cemetery"' in query


def test_parenthetical_alias_does_not_break_quoted_name():
    query = query_text(
        'John Nawham ("Stonewall John")',
        ["gravestone", "burial ground"],
    )
    slash = chr(92)
    expected_name = '"John Nawham (' + slash + '"Stonewall John' + slash + '")"'
    assert query.startswith(expected_name)
    assert '("gravestone" OR "burial ground")' in query
def test_ordinary_names_keep_their_existing_quoted_form():
    query = query_text("John Greene of Quidnessett", ["debt", "payment"])
    assert query == '"John Greene of Quidnessett" ("debt" OR "payment")'


def test_single_backslash_is_escaped_in_quoted_name():
    name = "John\\Greene"
    query = query_text(name, ["debt"])
    assert query == '"John\\\\Greene" ("debt")'

def test_reframed_lenses_describe_record_finding_scopes():
    expected = {
        "migration_mobility_records",
        "labor_service_and_contract_records",
        "enslavement_captivity_and_freedom_records",
        "indigenous_history_land_authority_records",
    }
    assert expected.issubset(LENSES)

    retired = {
        "irish_scottish_migration",
        "servant_indentured_status",
        "enslavement_captivity_status",
        "narragansett_indigenous_context",
    }
    assert retired.isdisjoint(LENSES)


def test_historically_loaded_terms_remain_retrieval_terms_not_person_attributes():
    enslavement_terms = LENSES["enslavement_captivity_and_freedom_records"]
    for term in ("Negro", "mulatto", "manumission", "freedom"):
        assert term in enslavement_terms

    indigenous_terms = LENSES["indigenous_history_land_authority_records"]
    for term in ("Narragansett", "Niantic", "sachem", "Indian land", "Indian deed"):
        assert term in indigenous_terms
    assert "Indian" not in indigenous_terms

