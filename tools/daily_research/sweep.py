#!/usr/bin/env python3
"""Run a reproducible, review-gated daily source sweep for every people page."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import tempfile
import re
import time
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parents[2]
PEOPLE_DIR = ROOT / "people"
DEFAULT_OUTPUT = ROOT / "research_queue" / "daily_sweep"

# Lenses are discovery vocabularies for locating potentially relevant records.
# They do not describe the searched person, establish identity or status, or
# assign a source to a record family. Historical terminology is retrieval
# vocabulary only; any interpretation requires independent source assessment.
LENSES = {
    "migration_mobility_records": [
        "emigrant", "immigrant", "passenger", "passage", "transported",
        "arrival", "departure", "port", "Irish", "Ireland", "Scottish", "Scotland", "Ulster", "Donegal"
    ],
    "labor_service_and_contract_records": [
        "servant", "indentured", "bond servant", "redemptioner", "apprentice",
        "apprenticeship", "indenture", "term of service", "contract", "wages", "master"
    ],
    "enslavement_captivity_and_freedom_records": [
        "enslaved", "slave", "captive", "captivity", "manumission",
        "emancipation", "freedom", "redemption", "Negro", "mulatto"
    ],
    "indigenous_history_land_authority_records": [
        "Narragansett", "Niantic", "sachem", "interpreter", "Indian land",
        "Indian deed", "land claim", "land boundary", "treaty", "consent"
    ],
    "legal_property_records": [
        "deed", "land evidence", "probate", "will", "court", "testimony", "dower"
    ],
    "maritime_trade_network": [
        "ship", "vessel", "seaman", "merchant", "Newport", "Boston", "London"
    ],
    "church_civil_registration": [
        "church", "baptism", "marriage", "burial", "parish", "Quaker", "meeting"
    ],
    "regional_geography_variants": [
        "Quidnessett", "Cocumscussoc", "Warwick", "Kingstown", "Pawtuxet", "Narragansett"
    ],
    "identity_disambiguation": [
        "John Greene", "John Greene Sr", "John Greene Jr", "of Warwick", "of Newport",
        "of Quidnessett", "son of John", "alias"
    ],
    "paleography_scribal_variants": [
        "his marke", "her marke", "signed", "witness", "alias", "otherwise called", "X mark"
    ],
    "financial_transaction_network": [
        "debt", "creditor", "debtor", "account", "payment", "barter",
        "goods", "inventory", "estate", "land consideration", "merchant",
        "sloop", "cargo", "freight", "vessel", "Richard Smith", "Welcome"
    ],
    "burial_gravestone_trace": [
        "gravestone", "grave marker", "headstone", "tombstone", "epitaph",
        "burial", "burial ground", "cemetery", "family burial lot",
        "removed graves", "relocated cemetery"
    ],
    "archival_access_gaps": [
        "finding aid", "manuscript", "land evidence", "court records", "probate",
        "town records", "unindexed", "microfilm"
    ],
}

IA_ENDPOINT = "https://archive.org/advancedsearch.php"
LOC_ENDPOINT = "https://www.loc.gov/search/"


DISCOVERY_KEY_FIELDS = (
    "Name variants",
    "Documented activity window",
    "Place anchors",
    "Documented associates",
    "Record anchors",
)


def parse_discovery_key(text: str) -> dict[str, str]:
    """Extract only explicitly labeled Discovery Key search fields."""
    if "## Discovery Key" not in text:
        return {}

    block = text.split("## Discovery Key", 1)[1]
    block = block.split("\n## ", 1)[0]

    fields: dict[str, str] = {}

    lines = block.splitlines()
    current_field = None
    collected: list[str] = []

    def save_current() -> None:
        if current_field is not None and collected:
            fields[current_field] = "\n".join(collected).strip()

    for line in lines:
        match = re.match(r"- \*\*(.+?):\*\*\s*(.*)$", line)

        if match:
            save_current()
            current_field = None
            collected = []

            label = match.group(1).strip()
            value = match.group(2).strip()

            for field in DISCOVERY_KEY_FIELDS:
                if label == field or label.startswith(field + " ") or label.startswith(field + "("):
                    current_field = field
                    if value:
                        collected.append(value)
                    break
            continue

        if current_field is not None:
            stripped = line.strip()
            if stripped:
                collected.append(stripped)

    save_current()
    return fields


def person_names() -> list[dict[str, str]]:
    people = []
    for path in sorted(PEOPLE_DIR.glob("*.md")):
        if path.name == "README.md":
            continue

        page_text = path.read_text(errors="replace")
        title = next(
            (line.removeprefix("# ").strip() for line in page_text.splitlines()
             if line.startswith("# ")),
            path.stem.replace("_", " ").replace("-", " "),
        )

        people.append({
            "page": str(path.relative_to(ROOT)),
            "name": title,
            "text": page_text,
        })
    return people


def _quote_search_phrase(value: str) -> str:
    """Quote a search phrase without letting embedded quotes break its syntax."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def query_text(name: str, terms: list[str]) -> str:
    # Keep names and lens terms as separate quoted phrases.
    quoted_name = _quote_search_phrase(name)
    quoted_terms = " OR ".join(_quote_search_phrase(term) for term in terms)
    return f"{quoted_name} ({quoted_terms})"


def discovery_name_atoms(person: dict[str, str]):
    """
    Return conservative corpus-derived searchable person atoms.

    Search inputs may come only from:
    - the page subject;
    - explicitly structured Discovery Key Name variants;
    - explicitly structured Discovery Key Documented associates.

    Ordinary prose is deliberately not mined for names. A corpus mention
    becomes a search input only; it does not establish identity or a
    relationship.
    """
    from discovery_key import (
        EXPLICIT,
        EXCLUDED,
        DiscoveryAtom,
        normalize_field_value,
    )

    discovery_key = parse_discovery_key(person["text"])

    atoms = normalize_field_value(
        person["name"],
        "Name variants",
        discovery_key.get("Name variants", ""),
    )

    associates = _parse_documented_associates(
        person["name"],
        discovery_key.get("Documented associates", ""),
    )
    atoms.extend(associates)

    # The page subject is always a searchable corpus person atom.
    subject = person["name"].strip()
    if subject:
        atoms.append(
            DiscoveryAtom(
                person=person["name"],
                field="Page subject",
                value=subject,
                status=EXPLICIT,
            )
        )

    seen: set[tuple[str, str]] = set()
    unique = []

    for atom in atoms:
        if atom.status == EXCLUDED:
            continue

        key = (atom.field, atom.value.casefold())
        if key in seen:
            continue

        seen.add(key)
        unique.append(atom)

    return unique


def _parse_documented_associates(
    person: str,
    value: str,
):
    """Extract associate names while preserving original source wording."""
    from discovery_key import EXPLICIT, DiscoveryAtom

    atoms: list[DiscoveryAtom] = []

    for raw_line in value.splitlines():
        line = raw_line.strip().lstrip("-").strip()
        if not line:
            continue

        for raw_segment in _split_associate_text(line, ";"):
            source_text = raw_segment.strip()
            candidate = source_text.replace("**", "").strip()
            if not candidate:
                continue

            name_part, relationship_context = _associate_name_and_context(
                candidate
            )

            names = _split_associate_text(name_part, "+")
            if re.match(
                r"^parents(?:\s|$)",
                relationship_context,
                re.IGNORECASE,
            ):
                pair = re.match(
                    r"^(.+?)\s+and\s+(.+)$",
                    name_part,
                    re.IGNORECASE,
                )
                if pair:
                    names = [pair.group(1).strip(), pair.group(2).strip()]

            for name in names:
                name = name.strip()
                if not name or _is_non_person_associate(name):
                    continue

                atoms.append(
                    DiscoveryAtom(
                        person=person,
                        field="Documented associates",
                        value=name,
                        status=EXPLICIT,
                        relationship_context=relationship_context,
                        source_text=source_text,
                    )
                )

    return atoms


def _split_associate_text(value: str, delimiter: str) -> list[str]:
    """Split outside parentheses and quoted text."""
    parts = []
    start = 0
    depth = 0
    quote = None
    curly_quote_end = None

    for index, char in enumerate(value):
        if curly_quote_end:
            if char == curly_quote_end:
                curly_quote_end = None
        elif quote:
            if char == quote:
                quote = None
        elif char == '"':
            quote = '"'
        elif char == "“":
            curly_quote_end = "”"
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        elif char == delimiter and depth == 0:
            if delimiter != "+" or (
                index > 0
                and index + 1 < len(value)
                and value[index - 1].isspace()
                and value[index + 1].isspace()
            ):
                parts.append(value[start:index])
                start = index + 1

    parts.append(value[start:])
    return parts


def _has_relationship_context(value: str) -> bool:
    """Recognize explicit relationships and identifiable social/legal roles."""
    relationship_terms = (
        r"\b(?:wife|husband|spouse|mother|father|parent|son|daughter|"
        r"brother|sister|in-law|widow|widower|child|grandchild|"
        r"granddaughter|grandson|witness|co-witness|buyer|seller|"
        r"executor|administrator|guardian|estate managers?|associate|"
        r"neighbor|neighbour|parents)\b"
    )
    return bool(re.search(relationship_terms, value, re.IGNORECASE))


def _associate_name_and_context(candidate: str) -> tuple[str, str]:
    """Extract clear relationship wording without consuming research leads."""
    match = re.match(r"^(.*?)\s*\((.*)\)\s*$", candidate)
    if match:
        possible_context = match.group(2).strip()
        if _has_relationship_context(possible_context):
            return match.group(1).strip(), possible_context

    # A spaced dash introduces context only when its wording is recognizable.
    parts = re.split(r"\s+(?:—|–|-)\s+", candidate, maxsplit=1)
    if len(parts) == 2 and _has_relationship_context(parts[1]):
        return parts[0].strip(), parts[1].strip()

    return candidate.strip(), ""

def _is_non_person_associate(value: str) -> bool:
    """Return True only for clearly non-person associate expressions."""
    lowered = value.strip().casefold()

    if lowered.startswith(("the ", "his ", "her ", "none ")):
        return True

    if lowered.startswith(("sons ", "son ", "daughters ", "daughter ",
                            "brothers ", "brother ", "sisters ", "sister ")):
        return True

    if " network" in lowered:
        return True

    if " household" in lowered:
        return True

    if lowered.startswith("the estate of "):
        return True

    if lowered.endswith(" line"):
        return True

    return False


def ia_search(session: requests.Session, query: str, rows: int) -> list[dict]:
    response = session.get(
        IA_ENDPOINT,
        params={
            "q": query,
            "fl[]": ["identifier", "title", "creator", "date", "description"],
            "rows": rows,
            "page": 1,
            "output": "json",
        },
        timeout=30,
    )
    response.raise_for_status()
    docs = response.json().get("response", {}).get("docs", [])
    return [
        {
            "source": "internet_archive",
            "record_id": doc.get("identifier"),
            "title": doc.get("title"),
            "creator": doc.get("creator"),
            "date": doc.get("date"),
            "url": f"https://archive.org/details/{doc.get('identifier')}" if doc.get("identifier") else None,
            "description": doc.get("description"),
        }
        for doc in docs
    ]


def loc_search(session: requests.Session, query: str, rows: int) -> list[dict]:
    response = session.get(
        LOC_ENDPOINT,
        params={"q": query, "fo": "json", "c": rows},
        timeout=30,
    )
    response.raise_for_status()
    return [
        {
            "source": "library_of_congress",
            "record_id": item.get("id"),
            "title": item.get("title"),
            "creator": item.get("contributor") or item.get("contributor_names"),
            "date": item.get("date"),
            "url": item.get("id"),
            "description": item.get("description"),
        }
        for item in response.json().get("results", [])
    ]


def source_result_status(source_record: dict) -> str:
    """Classify one catalog without hiding its own search failure."""
    if source_record.get("results"):
        return "FOUND"
    if source_record.get("error"):
        return "ERROR"
    return "NO_RESULTS"


def aggregate_query_status(source_results: dict) -> str:
    """Summarize catalog outcomes without hiding partial failures."""
    statuses = [
        source_record.get("status")
        for source_record in source_results.values()
    ]

    if "FOUND" in statuses:
        return "PARTIAL" if "ERROR" in statuses else "FOUND"
    if "ERROR" in statuses:
        return "ERROR"
    return "NO_RESULTS"


def safe_slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:80]


def run(args: argparse.Namespace) -> tuple[Path, Path]:
    run_date = args.date or dt.date.today().isoformat()
    output_dir = Path(args.output) if args.output else DEFAULT_OUTPUT
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = output_dir / f"{run_date}.jsonl"
    summary_path = output_dir / f"{run_date}.summary.json"
    existing_outputs = [path for path in (result_path, summary_path) if path.exists()]
    if existing_outputs:
        names = ", ".join(str(path) for path in existing_outputs)
        raise FileExistsError(f"Refusing to overwrite existing research output(s): {names}. Choose a new --date or --output directory.")
    staging_dir = Path(tempfile.mkdtemp(prefix=f".{run_date}.staging-", dir=output_dir))
    result_temp_path = staging_dir / "results.jsonl"
    summary_temp_path = staging_dir / "summary.json"
    try:
        people = person_names()
        lenses = list(LENSES.items())
        session = requests.Session()
        session.headers.update({"User-Agent": "joan-archive-daily-research/1.0 (research use; contact repository owner)"})
        records = []
        query_count = 0
        # Pause LOC for this run after rate limiting or service unavailability.
        loc_paused_reason = None

        with result_temp_path.open("w", encoding="utf-8") as output:
            for person in people:
                discovery_atoms = discovery_name_atoms(person)

                for atom in discovery_atoms:
                    for lens, terms in lenses:
                        if args.max_queries and query_count >= args.max_queries:
                            break
                        query = query_text(atom.value, terms)
                        base = {
                            "run_date": run_date,
                            "person_page": person["page"],
                            "person_name": person["name"],
                            "discovery_atom": atom.value,
                            "discovery_field": atom.field,
                            "discovery_status": atom.status,
                            "relationship_context": getattr(atom, "relationship_context", ""),
                            "discovery_source_text": getattr(atom, "source_text", ""),
                            "lens": lens,
                            "query": query,
                            "status": "DRY_RUN" if args.dry_run else "PENDING_HUMAN_REVIEW",
                            "results": [],
                        }
                        if not args.dry_run:
                            source_results = {}

                            for source_name, search in (
                                ("internet_archive", ia_search),
                                ("library_of_congress", loc_search),
                            ):
                                source_record = {"results": []}

                                if source_name == "library_of_congress" and loc_paused_reason:
                                    error_text = f"Skipped: {loc_paused_reason}"
                                    source_record["error"] = error_text
                                    base.setdefault("errors", []).append({
                                        "source": source_name,
                                        "error": error_text,
                                    })
                                else:
                                    try:
                                        source_record["results"] = search(
                                            session, query, args.rows
                                        )
                                    except Exception as error:
                                        error_text = str(error)
                                        source_record["error"] = error_text
                                        base.setdefault("errors", []).append({
                                            "source": source_name,
                                            "error": error_text,
                                        })

                                        if (
                                            source_name == "library_of_congress"
                                            and isinstance(error, requests.HTTPError)
                                            and error.response is not None
                                            and error.response.status_code in (429, 503)
                                        ):
                                            status_code = error.response.status_code
                                            loc_paused_reason = (
                                                f"LOC requests paused for the remainder "
                                                f"of this run after HTTP {status_code}."
                                            )

                                source_record["status"] = source_result_status(
                                    source_record
                                )
                                source_results[source_name] = source_record
                                base["results"].extend(source_record["results"])
                                time.sleep(args.delay)

                            base["source_results"] = source_results
                            base["status"] = aggregate_query_status(source_results)
                        output.write(json.dumps(base, ensure_ascii=True) + "\n")
                        records.append(base)
                        query_count += 1
                if args.max_queries and query_count >= args.max_queries:
                    break
            output.flush()
            os.fsync(output.fileno())

        summary = {
            "run_date": run_date,
            "people_pages": len(people),
            "lenses": len(lenses),
            "queries_run": query_count,
            "dry_run": args.dry_run,
            "found_queries": sum(item["status"] == "FOUND" for item in records),
            "partial_queries": sum(item["status"] == "PARTIAL" for item in records),
            "no_result_queries": sum(item["status"] == "NO_RESULTS" for item in records),
            "error_queries": sum(item["status"] == "ERROR" for item in records),
            "note": "Candidates and negative results require human review; no claim is verified by this sweep.",
        }
        # Flush and sync the summary while its writable handle is open.
        with summary_temp_path.open("w", encoding="utf-8") as summary_output:
            summary_output.write(json.dumps(summary, indent=2) + "\n")
            summary_output.flush()
            os.fsync(summary_output.fileno())

        # Reject malformed staging data before creating either final output.
        staged_count = 0
        with result_temp_path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    raise ValueError(f"Empty staged JSONL record at line {line_number}")
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError(f"Staged JSONL record {line_number} is not an object")
                staged_count += 1

        staged_summary = json.loads(summary_temp_path.read_text(encoding="utf-8"))
        if not isinstance(staged_summary, dict):
            raise ValueError("Staged summary is not a JSON object")
        if staged_count != query_count or staged_summary.get("queries_run") != staged_count:
            raise ValueError("Staged JSONL record count does not match query count")

        # Hard-link publication is exclusive: it fails rather than replacing history.
        # The dated filenames remain unchanged for existing consumers.
        os.link(result_temp_path, result_path)
        try:
            os.link(summary_temp_path, summary_path)
        except BaseException:
            # Roll back only the result link this run created, never another run's file.
            if result_path.exists() and result_path.stat().st_ino == result_temp_path.stat().st_ino:
                result_path.unlink()
            raise

        return result_path, summary_path
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="UTC run date, defaults to today")
    parser.add_argument("--output", help="Output directory, defaults to research_queue/daily_sweep")
    parser.add_argument("--rows", type=int, default=10, help="Results per catalog and query")
    parser.add_argument("--delay", type=float, default=0.25, help="Seconds between catalog requests")
    parser.add_argument("--max-queries", type=int, default=0, help="Limit queries for a smoke test; 0 means all")
    parser.add_argument("--dry-run", action="store_true", help="Generate the full query matrix without network calls")
    args = parser.parse_args()
    result_path, summary_path = run(args)
    print(f"Wrote {result_path}")
    print(f"Wrote {summary_path}")


if __name__ == "__main__":
    main()
