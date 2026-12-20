"""Deterministic discovery plan for published historical research.

Planning only: this module performs no network requests and does not
treat publication-search results as verified historical evidence.
"""

from __future__ import annotations


def _record(
    plan_id: str,
    family: str,
    target: str,
    query: str,
    purpose: str,
    cautions: list[str],
) -> dict:
    return {
        "plan_id": plan_id,
        "family": family,
        "target": target,
        "query": query,
        "purpose": purpose,
        "cautions": cautions,
        "status": "PLANNED_NOT_RUN",
        "evidence_status": "NOT_VERIFIED",
        "human_review_required": True,
    }


def build_published_research_plan() -> list[dict]:
    """Return a stable, reviewable plan without executing searches."""
    plan = [
        _record(
            "PUB-JOAN-001",
            "joan_published_research",
            "Joan / Joane Greene of Quidnessett",
            '"Joan Greene" Quidnessett OR "Joane Greene" Rhode Island',
            "Find published scholarship and genealogical discussion "
            "that specifically addresses Joan Greene.",
            [
                "Joan has only a single confirmed appearance in the current evidence base; "
                "do not imply that a publication search establishes more.",
                "Separate published claims from primary-source evidence.",
                "Do not identify Joan as Anashuecot without direct evidence.",
            ],
        ),
        _record(
            "PUB-JOHN-001",
            "john_greene_published_research",
            "John Greene of Quidnessett",
            '"John Greene" Quidnessett OR Narragansett Rhode Island genealogy',
            "Locate published work discussing John Greene, his land, "
            "associates, and documented identity.",
            [
                "Distinguish Quidnessett John Greene from Warwick and "
                "Newport men of similar names.",
                "Green, Grene, and Greane variants may identify different "
                "people; verify identity in each source.",
            ],
        ),
        _record(
            "PUB-SMITH-001",
            "richard_smith_published_research",
            "Richard Smith of Rhode Island",
            '"Richard Smith" Narragansett Rhode Island history',
            "Find publications about Richard Smith, his household, "
            "records, associates, and regional networks.",
            [
                "Do not infer that every Richard Smith reference concerns "
                "the same person.",
                "Association or shared location alone does not prove a "
                "service, financial, family, or legal relationship.",
            ],
        ),
        _record(
            "PUB-WILLIAMS-001",
            "roger_williams_published_research",
            "Roger Williams",
            '"Roger Williams" Rhode Island colonial legal history',
            "Find scholarship relevant to Roger Williams, colonial "
            "governance, land, and legal or political methods.",
            [
                "Keep Roger Williams distinct from other people named "
                "Williams.",
                "Use cited records to assess relevance to the Greene "
                "research rather than assuming a connection.",
            ],
        ),
        _record(
            "PUB-GORTON-001",
            "samuel_gorton_crown_and_legal_strategy",
            "Samuel Gorton and Crown petitions or legal strategy",
            '"Samuel Gorton" Crown petition OR English legal strategy',
            "Locate published research on Gorton's appeals to English "
            "authority, Crown petitions, land claims, and associates.",
            [
                "The identity of any John Greene involved in a Gorton-"
                "associated event is not established and must not be assumed.",
                "Do not transfer evidence about a Gorton-associated John "
                "to Quidnessett John Greene without source-based linkage.",
                "Separate the publication author's interpretation from "
                "the underlying historical records.",
            ],
        ),
        _record(
            "PUB-WILLIAMS-002",
            "unresolved_williams_identity",
            "Unresolved person or persons named Williams",
            '"Williams" Gorton Greene Rhode Island colonial records',
            "Explore Williams-name leads appearing in published work "
            "without presupposing which person is intended.",
            [
                "Do not assume or equate an unresolved Williams with "
                "Roger Williams without evidence.",
                "Record full names, dates, places, and cited sources before "
                "linking people across publications.",
            ],
        ),
    ]

    return plan
