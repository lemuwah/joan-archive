"""Regression tests for uncertainty-preserving associate discovery."""

from discovery_key import normalize_field_value
from sweep import _parse_documented_associates


def test_associate_preserves_uncertain_relationship_context():
    atoms = _parse_documented_associates(
        "Elizabeth",
        "Joan Greene (mother-in-law — contact plausible, not documented)",
    )

    assert len(atoms) == 1
    assert atoms[0].value == "Joan Greene"
    assert atoms[0].relationship_context == (
        "mother-in-law — contact plausible, not documented"
    )


def test_household_association_preserves_indirect_context():
    atoms = _parse_documented_associates(
        "Edward Greenman",
        "Joan Greene (household of his longtime associate)",
    )

    assert len(atoms) == 1
    assert atoms[0].value == "Joan Greene"
    assert atoms[0].relationship_context == (
        "household of his longtime associate"
    )


def test_parent_pair_is_split_into_individual_search_atoms():
    atoms = _parse_documented_associates(
        "Henry Greene",
        "John Greene Sr. and Joan Greene (parents)",
    )

    assert [atom.value for atom in atoms] == [
        "John Greene Sr.",
        "Joan Greene",
    ]
    assert all(atom.relationship_context == "parents" for atom in atoms)


def test_descriptive_deed_phrase_is_not_a_name_variant():
    atoms = normalize_field_value(
        "James Greene",
        "Name variants",
        'James Greene; **"natural son of John and Joan Greene"**',
    )

    assert all(
        atom.value != "natural son of John and Joan Greene"
        for atom in atoms
    )


def test_parent_pair_splits_without_losing_qualifier():
    atoms = _parse_documented_associates(
        "Henry Greene",
        "John Greene Sr. and Joan Greene (parents — compilation-sourced)",
    )

    assert [atom.value for atom in atoms] == [
        "John Greene Sr.",
        "Joan Greene",
    ]
    assert all(
        atom.relationship_context == "parents — compilation-sourced"
        for atom in atoms
    )

def test_semicolon_inside_relationship_parentheses_does_not_split_entry():
    atoms = _parse_documented_associates(
        "Edward Greene",
        'Henry Tibbitts (father-in-law; 1682 deed witness "H Tibbits Mark")',
    )

    assert len(atoms) == 1
    assert atoms[0].value == "Henry Tibbitts"
    assert atoms[0].relationship_context == (
        'father-in-law; 1682 deed witness "H Tibbits Mark"'
    )
    assert atoms[0].source_text == (
        'Henry Tibbitts (father-in-law; 1682 deed witness "H Tibbits Mark")'
    )


def test_semicolon_inside_quoted_text_does_not_split_entry():
    atoms = _parse_documented_associates(
        "Researcher",
        '"John Greene; WHICH John is UNRESOLVED" — father',
    )

    assert len(atoms) == 1
    assert atoms[0].value == '"John Greene; WHICH John is UNRESOLVED"'
    assert atoms[0].relationship_context == "father"


def test_plus_separates_compound_associates_and_preserves_provenance():
    atoms = _parse_documented_associates(
        "Sarah Greene Flounders",
        "Edward Greenman + John Greene of Newport "
        "(estate managers for the widow and child)",
    )

    assert [atom.value for atom in atoms] == [
        "Edward Greenman",
        "John Greene of Newport",
    ]
    assert all(
        atom.relationship_context == "estate managers for the widow and child"
        for atom in atoms
    )
    assert all(
        atom.source_text.startswith("Edward Greenman + John Greene")
        for atom in atoms
    )


def test_parenthetical_name_alias_is_not_mistaken_for_relationship():
    atoms = _parse_documented_associates(
        "Henry Tibbitts",
        "Henry Tibbitts (H. Tibbits)",
    )

    assert len(atoms) == 1
    assert atoms[0].value == "Henry Tibbitts (H. Tibbits)"
    assert atoms[0].relationship_context == ""


def test_unresolved_identity_is_preserved_without_resolution():
    atoms = _parse_documented_associates(
        "Sarah Greene Flounders",
        '**"John Greene" — father, WHICH John is UNRESOLVED**',
    )

    assert len(atoms) == 1
    assert atoms[0].value == '"John Greene"'
    assert atoms[0].relationship_context == (
        "father, WHICH John is UNRESOLVED"
    )
    assert atoms[0].status == "EXPLICIT"


def test_compound_and_is_not_split_without_explicit_parent_context():
    atoms = _parse_documented_associates(
        "Henry Tibbitts",
        "Henry Tibbitts Jr. and John Tibbetts (1700 riot case)",
    )

    assert len(atoms) == 1
    assert atoms[0].value == (
        "Henry Tibbitts Jr. and John Tibbetts (1700 riot case)"
    )
    assert atoms[0].relationship_context == ""
    assert atoms[0].source_text == (
        "Henry Tibbitts Jr. and John Tibbetts (1700 riot case)"
    )


def test_geographic_qualifier_is_preserved():
    atoms = _parse_documented_associates(
        "Researcher",
        "John Greene of Narragansett",
    )

    assert len(atoms) == 1
    assert atoms[0].value == "John Greene of Narragansett"


def test_apostrophe_in_personal_name_is_not_treated_as_a_quote():
    atoms = _parse_documented_associates(
        "Researcher",
        "O'Neil; John Greene",
    )

    assert [atom.value for atom in atoms] == ["O'Neil", "John Greene"]


def test_event_parenthetical_is_not_reclassified_as_relationship():
    for wording in (
        "Henry Tibbitts (1682 deed)",
        "Henry Tibbitts (land purchase)",
        "Henry Tibbitts (killed in a riot)",
    ):
        atoms = _parse_documented_associates("Researcher", wording)
        assert len(atoms) == 1
        assert atoms[0].value == wording
        assert atoms[0].relationship_context == ""
        assert atoms[0].source_text == wording


def test_unrecognized_dash_description_is_preserved():
    wording = "Henry Tibbitts — 1700 riot case"
    atoms = _parse_documented_associates("Researcher", wording)

    assert len(atoms) == 1
    assert atoms[0].value == wording
    assert atoms[0].relationship_context == ""
    assert atoms[0].source_text == wording


def test_recognized_dash_relationship_is_extracted():
    atoms = _parse_documented_associates(
        "Researcher",
        "John Greene — father, identity unresolved",
    )

    assert len(atoms) == 1
    assert atoms[0].value == "John Greene"
    assert atoms[0].relationship_context == "father, identity unresolved"
    assert atoms[0].source_text == (
        "John Greene — father, identity unresolved"
    )
