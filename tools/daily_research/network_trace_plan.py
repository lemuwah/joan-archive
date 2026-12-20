"""Conservative, dry-run query plan for tracing Greene/Smith money and trade.

This module plans searches only. It does not access the network, write research
results, establish identities, or promote candidates to verified evidence.
"""

from __future__ import annotations

from typing import Any


JOHN_VARIANTS = (
    "John Greene of Quidnessett",
    "John Greene",
    "John Green",
    "John Grene",
    "John Greane",
    "John Greene Senr",
    "John Greene Sr",
    "John Green of Narragansett",
    "Jon Green",
    "Jn Green",
)

FINANCIAL_TERMS = (
    "account",
    "debt",
    "creditor",
    "debtor",
    "payment",
    "paid",
    "consideration",
    "goods",
    "barter",
    "inventory",
    "estate",
    "obligation",
)

SERVICE_TERMS = (
    "servant",
    "master",
    "apprentice",
    "service",
    "wages",
    "account",
    "goods",
    "debt",
    "witness",
    "testimony",
)

MARITIME_TERMS = (
    "sloop",
    "vessel",
    "ship",
    "cargo",
    "freight",
    "merchant",
    "mariner",
    "passenger",
    "port",
    "Newport",
    "Boston",
    "London",
)

LAND_LEGAL_TERMS = (
    "deed",
    "land",
    "purchase",
    "consideration",
    "payment",
    "court",
    "testimony",
    "witness",
    "probate",
    "inventory",
    "debt",
)

IDENTITY_TERMS = (
    "alias",
    "otherwise called",
    "also known as",
    "of Quidnessett",
    "of Narragansett",
    "of Warwick",
    "of Newport",
    "son of",
    "servant",
    "master",
)

JOAN_TERMS = (
    "wife",
    "land",
    "deed",
    "life estate",
    "probate",
    "inventory",
    "witness",
    "household",
    "inheritance",
    "payment",
)

SMITH_ASSOCIATE_TERMS = (
    "John Fones",
    "Henry Tibbetts",
    "Henry Tybits",
    "Thomas Gould",
    "Edward Greenman",
)


def quote_phrase(value: str) -> str:
    """Quote one search phrase without silently dropping embedded quotes."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def phrase_or(terms: tuple[str, ...]) -> str:
    """Build a readable OR group from exact quoted phrases."""
    if not terms:
        raise ValueError("A query needs at least one search term.")
    return "(" + " OR ".join(quote_phrase(term) for term in terms) + ")"


def make_record(
    *,
    family: str,
    target: str,
    query: str,
    purpose: str,
    hypothesis_tested: str,
    cautions: tuple[str, ...],
) -> dict[str, Any]:
    """Return a consistently shaped, discovery-only planned query."""
    return {
        "plan_id": f"network-trace:{family}:{target}",
        "family": family,
        "target": target,
        "query": query,
        "purpose": purpose,
        "hypothesis_tested": hypothesis_tested,
        "cautions": list(cautions),
        "status": "PLANNED_NOT_RUN",
        "human_review_required": True,
        "evidence_status": "NOT_VERIFIED",
    }


def build_network_trace_plan() -> list[dict[str, Any]]:
    """Build a deterministic query plan without making network requests."""
    plan: list[dict[str, Any]] = []

    # Test direct financial connections across multiple name forms.
    for name in JOHN_VARIANTS:
        plan.append(
            make_record(
                family="john_smith_financial",
                target=f"{name} + Richard Smith",
                query=(
                    f"{quote_phrase(name)} AND "
                    f"{quote_phrase('Richard Smith')} AND "
                    f"{phrase_or(FINANCIAL_TERMS)}"
                ),
                purpose="Find possible shared accounts, debts, payments, goods, or obligations.",
                hypothesis_tested="Whether records connect this John name-form with Richard Smith in a financial context.",
                cautions=(
                    "Co-occurrence does not establish identity or a transaction.",
                    "Search-engine support for Boolean syntax may vary by catalog.",
                    "A result may refer to another person with the same or similar name.",
                ),
            )
        )

    # Test service-related possibilities without assuming service occurred.
    for name in JOHN_VARIANTS[:6]:
        plan.append(
            make_record(
                family="john_smith_service",
                target=f"{name} + Richard Smith",
                query=(
                    f"{quote_phrase(name)} AND "
                    f"{quote_phrase('Richard Smith')} AND "
                    f"{phrase_or(SERVICE_TERMS)}"
                ),
                purpose="Look for records relevant to service, apprenticeship, wages, or testimony.",
                hypothesis_tested="Whether a record supports, contradicts, or leaves unresolved a service relationship.",
                cautions=(
                    "Servant or apprentice status is a question, not an assumed fact.",
                    "Name co-occurrence alone cannot establish a personal relationship.",
                ),
            )
        )

    # Search Smith's network independently in case John is not named or indexed.
    plan.append(
        make_record(
            family="smith_network_without_john",
            target="Richard Smith financial and trading network",
            query=(
                f"{quote_phrase('Richard Smith')} AND "
                f"{phrase_or(FINANCIAL_TERMS + MARITIME_TERMS)}"
            ),
            purpose="Find Smith-associated accounts, trade, vessels, goods, and obligations that may lead to other records.",
            hypothesis_tested="Whether Smith's records reveal independently traceable people, transactions, or routes relevant to the research.",
            cautions=(
                "Do not assume every Richard Smith result concerns the Cocumscussoc household.",
                "A lead to another person is not evidence that John participated.",
            ),
        )
    )

    # Search named local associates independently; do not presume relationships.
    for associate in SMITH_ASSOCIATE_TERMS:
        plan.append(
            make_record(
                family="named_local_associates",
                target=associate,
                query=(
                    f"{quote_phrase(associate)} AND "
                    f"{phrase_or(FINANCIAL_TERMS + MARITIME_TERMS + LAND_LEGAL_TERMS)}"
                ),
                purpose=(
                    "Find independently indexed financial, maritime, land, or legal "
                    "records that may reveal additional people, transactions, or sources."
                ),
                hypothesis_tested=(
                    "Whether records involving this named associate provide a traceable "
                    "lead into the local network under investigation."
                ),
                cautions=(
                    "Including this person as a search target does not establish a relationship with John Greene or Richard Smith.",
                    "A name match alone is not evidence of identity, a relationship, or a transaction.",
                    "Catalog hits are discovery leads and require human review against the original source.",
                ),
            )
        )

    # Search the named vessel, but do not assume it was the only vessel involved.
    plan.append(
        make_record(
            family="named_vessel_welcome",
            target="Welcome",
            query=(
                f"{quote_phrase('Welcome')} AND "
                f"{phrase_or(MARITIME_TERMS + ('Richard Smith', 'John Greene', 'cargo', 'freight'))}"
            ),
            purpose="Locate records mentioning Welcome alongside maritime, commercial, or Greene/Smith terms.",
            hypothesis_tested="Whether Welcome appears in records that can be independently connected to the relevant people or region.",
            cautions=(
                "A vessel named Welcome may be unrelated to Richard Smith.",
                "Do not assume Welcome was the only vessel used.",
                "Vessel names may be shared by multiple ships.",
            ),
        )
    )

    # Test the reported 1676 peace-negotiation connection as an open lead.
    plan.append(
        make_record(
            family="1676_potuck_peace_negotiation",
            target="John Greene / Richard Smith / Welcome / Potuck-Potick",
            query=(
                f"{phrase_or(('Welcome', 'Richard Smith'))} AND "
                f"{phrase_or(('John Greene', 'John Green', 'Potuck', 'Potick'))} AND "
                f"{phrase_or(('peace', 'negotiation', 'sachem', '1676'))}"
            ),
            purpose=(
                "Test whether catalog records connect the reported 1676 "
                "transport and peace-negotiation lead with the named people "
                "or vessel."
            ),
            hypothesis_tested=(
                "Whether original records independently support any connection "
                "among a candidate John Greene, Richard Smith, Welcome, and "
                "Potuck/Potick in the reported 1676 context."
            ),
            cautions=(
                "The reported transport and peace-negotiation connection is a lead to verify, not an established finding.",
                "Co-occurrence does not establish that a John Greene is the Quidnessett John.",
                "Potuck and Potick are search variants, not a declaration that every occurrence names the same person.",
                "A catalog hit is discovery-only; inspect the original record and its provenance.",
                "Do not infer vessel ownership, passenger identity, or a completed voyage from a search match.",
            ),
        )
    )

    # Search the reported Indigenous name variants independently.
    # These queries do not require Greene, Smith, or Welcome to be indexed
    # in the same catalog record.
    for name_variant in ("Potuck", "Potick"):
        plan.append(
            make_record(
                family="1676_potuck_name_variant",
                target=f"{name_variant} + 1676 / sachem / peace",
                query=(
                    f"{quote_phrase(name_variant)} AND "
                    f"{phrase_or(('1676', 'sachem', 'peace', 'negotiation'))}"
                ),
                purpose=(
                    "Find independently indexed records containing this name "
                    "variant in a possible 1676 sachem or peace-negotiation context."
                ),
                hypothesis_tested=(
                    "Whether sources using this spelling provide a traceable "
                    "historical lead relevant to the reported 1676 event."
                ),
                cautions=(
                    "Potuck and Potick are search variants, not proof of a shared identity.",
                    "A name match does not establish a connection to John Greene, Richard Smith, or Welcome.",
                    "Catalog results are discovery leads; inspect the original source and provenance.",
                    "No identity or historical claim is verified by this query.",
                ),
            )
        )

    plan.append(
        make_record(
            family="broader_maritime_network",
            target="Greene, Smith, and regional maritime activity",
            query=(
                f"{phrase_or(('John Greene', 'John Green', 'Richard Smith'))} AND "
                f"{phrase_or(MARITIME_TERMS)}"
            ),
            purpose="Search beyond a single named vessel for maritime records and possible routes.",
            hypothesis_tested="Whether records connect any candidate Greene/Smith name with maritime activity.",
            cautions=(
                "The query does not establish that all name-forms identify the same people.",
                "Do not infer a voyage, passenger role, or vessel ownership from a catalog match alone.",
            ),
        )
    )

    # Search land and court records where money may be described indirectly.
    for name in JOHN_VARIANTS:
        plan.append(
            make_record(
                family="land_legal_transactions",
                target=name,
                query=f"{quote_phrase(name)} AND {phrase_or(LAND_LEGAL_TERMS)}",
                purpose="Find deeds, court records, witnesses, consideration, probate, and possible payment trails.",
                hypothesis_tested="Whether legal or property records reveal transactions or connections that can be followed to original documents.",
                cautions=(
                    "A deed's stated consideration may not prove the full economic arrangement.",
                    "A similar name is not sufficient to merge two identities.",
                ),
            )
        )

    # Test alternative identity and indexing forms rather than resolving them in code.
    for name in JOHN_VARIANTS:
        plan.append(
            make_record(
                family="identity_and_name_variants",
                target=name,
                query=f"{quote_phrase(name)} AND {phrase_or(IDENTITY_TERMS)}",
                purpose="Find alias language, kinship wording, place associations, and alternate identity clues.",
                hypothesis_tested="Whether the record supplies evidence for or against connecting a name-form to John of Quidnessett.",
                cautions=(
                    "Do not force all John Greene/Green records into one identity.",
                    "Do not assume a record's own identity attribution is correct without checking its source.",
                ),
            )
        )

    # Joan's branch is a lead-finding route, not a claim that these records exist.
    plan.append(
        make_record(
            family="joan_directed_leads",
            target="Joan Greene",
            query=f"{quote_phrase('Joan Greene')} AND {phrase_or(JOAN_TERMS)}",
            purpose="Look for independently sourced household, land, probate, witness, or inheritance leads.",
            hypothesis_tested="Whether any additional source can be located that may be relevant to the Joan named in the 1682 deed.",
            cautions=(
                "The 1682 deed remains the confirmed appearance identified by the archive.",
                "Do not identify another Joan as John Greene's wife without documentary support.",
                "Do not presume enslavement, deportation, ancestry, or any other life history from a search result.",
            ),
        )
    )

    # Investigate burial and gravestone records without assigning identities by surname or place.
    burial_terms = (
        "gravestone",
        "grave marker",
        "headstone",
        "tombstone",
        "epitaph",
        "burial",
        "burial ground",
        "cemetery",
        "family burial lot",
        "removed graves",
        "relocated cemetery",
        "North Kingstown",
        "Quidnessett",
        "1950s",
    )
    plan.append(
        make_record(
            family="burial_gravestone_trace",
            target="Greene family burial and gravestone leads, Quidnessett / North Kingstown",
            query=(
                f"{phrase_or(('John Greene', 'John Green', 'Greene family'))} AND "
                f"{phrase_or(burial_terms)}"
            ),
            purpose=(
                "Locate burial, gravestone, cemetery, family-lot, and possible "
                "grave-relocation records that may identify people, places, "
                "and documented movements."
            ),
            hypothesis_tested=(
                "Whether original or well-provenanced records establish who was "
                "buried at a particular place and whether any graves or markers "
                "were moved."
            ),
            cautions=(
                "A surname or Quidnessett location alone does not identify a grave as Greene family or Joan Greene.",
                "Treat the reported 1950s grave movement as a lead to verify, not an established event.",
                "Distinguish a grave, a gravestone, a burial ground, and a relocated marker; they are not interchangeable.",
                "Record the source, date, exact location, and named individuals separately when available.",
                "Catalog hits and family tradition are discovery leads; seek original records, photographs, maps, or documented relocation records.",
            ),
        )
    )

    # Search place and relocation history independently of Greene name mentions.
    plan.append(
        make_record(
            family="burial_place_relocation_trace",
            target="Quidnessett / North Kingstown burial places and possible marker movements",
            query=(
                f"{phrase_or(('Quidnessett', 'North Kingstown'))} AND "
                f"{phrase_or((
                    'burial ground',
                    'family burial lot',
                    'cemetery',
                    'cemetery map',
                    'gravestone',
                    'grave marker',
                    'removed graves',
                    'relocated cemetery',
                    'old map',
                    'land evidence',
                    '1950s',
                ))}"
            ),
            purpose=(
                "Find place-based records about burial grounds, cemetery "
                "boundaries, historic maps, land use, and possible grave or "
                "marker movements without requiring a Greene name in the record."
            ),
            hypothesis_tested=(
                "Whether independently sourced place histories, maps, or land "
                "records identify a burial location or document the movement "
                "of graves or markers."
            ),
            cautions=(
                "This query does not establish that any reported relocation occurred.",
                "A place match does not establish that a grave or marker belonged to a Greene or to Joan Greene.",
                "Distinguish movement of a marker from movement of human remains.",
                "Record the source, date, exact place, named people, and stated destination separately when available.",
                "Treat catalog matches and local tradition as discovery leads until their supporting evidence is examined.",
            ),
        )
    )


    # Trace Absolom-related leads without assuming the names identify one person.
    # Each record context is an independent route; search overlap is not identity proof.
    absolom_routes = (
        (
            "Absolom / Absalom — reported 1672 deed context",
            ("Absolom", "Absalom"),
            ("deed", "counselor", "counsellor", "witness", "Anashuecot", "John Fones"),
            "1672 deed lead involving Anashuecot and John Fones",
        ),
        (
            "Absolom / Absalom — reported 1679 affidavit context",
            ("Absolom", "Absalom"),
            ("affidavit", "counselor", "counsellor", "testimony", "witness", "John Greene"),
            "1679 affidavit lead; test the wording and named people against the source",
        ),
        (
            "Isaac Anthony — reported Indian Absolom camp-death context",
            ("Isaac Anthony",),
            ("camp", "died", "death", "Indian Absolom", "Absalom"),
            "Reported 1729–1733 camp-death record; date and identity require source verification",
        ),
    )
    for target, name_forms, context_terms, context_note in absolom_routes:
        plan.append(
            make_record(
                family="absolom_name_and_record_trail",
                target=target,
                query=(
                    f"{phrase_or(name_forms)} AND "
                    f"{phrase_or(context_terms)}"
                ),
                purpose=(
                    "Find catalog leads for a separately described historical record "
                    "context that may help test links among the Absolom-related leads."
                ),
                hypothesis_tested=(
                    "Whether independently sourced records provide evidence for or "
                    "against a connection among these leads, without presuming identity."
                ),
                cautions=(
                    "Absolom, Absalom, and Isaac Anthony are search forms, not established aliases for one person.",
                    "The reported 1672 deed, 1679 affidavit, and 1729–1733 camp-death lead are separate record contexts until evidence connects them.",
                    "A shared name, title, witness role, place, or search-result snippet does not establish identity or relationship.",
                    "Verify dates, wording, named participants, and provenance against the original record or a reliable image.",
                    "No result from this route establishes a connection to Joan Greene.",
                    context_note,
                ),
            )
        )

    return plan
