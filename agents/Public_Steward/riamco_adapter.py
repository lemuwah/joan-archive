from __future__ import annotations

from html.parser import HTMLParser
from math import ceil
from urllib.parse import urljoin

import requests

from agents.Public_Steward.research_engine import (
    RepositoryInaccessible,
    RepositoryResponse,
    ResearchRoute,
)


BASE_URL = "https://www.riamco.org/"
SEARCH_URL = urljoin(BASE_URL, "search")


class _Node:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        return " ".join(
            part.text() if isinstance(part, _Node) else part
            for part in self.children
        ).strip()

    def has_class(self, name):
        return name in self.attrs.get("class", "").split()

    def find_all(self, tag=None, class_name=None, element_id=None):
        found = []
        for child in self.children:
            if not isinstance(child, _Node):
                continue
            matches = (
                (tag is None or child.tag == tag)
                and (class_name is None or child.has_class(class_name))
                and (element_id is None or child.attrs.get("id") == element_id)
            )
            if matches:
                found.append(child)
            found.extend(
                child.find_all(tag, class_name, element_id)
            )
        return found

    def first(self, tag=None, class_name=None, element_id=None):
        matches = self.find_all(tag, class_name, element_id)
        return matches[0] if matches else None


class _TreeParser(HTMLParser):
    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img",
        "input", "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(_Node(tag, attrs))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if data.strip():
            self.stack[-1].children.append(data.strip())


def _clean(node):
    return " ".join(node.text().split()) if node else ""


def _absolute(href):
    return urljoin(BASE_URL, href) if href else None


def _integer(node):
    value = _clean(node)
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_inventory(table):
    inventory = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if not cells:
            continue

        link = cells[1].first("a") if len(cells) > 1 else None
        inventory.append({
            "level": _clean(cells[0]) if len(cells) > 0 else "",
            "container": _clean(cells[1]) if len(cells) > 1 else "",
            "scope": _clean(cells[2]) if len(cells) > 2 else "",
            "date": _clean(cells[3]) if len(cells) > 3 else "",
            "url": _absolute(link.attrs.get("href")) if link else None,
            "inventory_row_id": row.attrs.get("id"),
        })
    return inventory


def _parse_record(row):
    title_node = row.first("div", "result-title")
    title_link = title_node.first("a") if title_node else None

    fields = {}
    definition_list = row.first("dl")
    if definition_list:
        children = [
            child for child in definition_list.children
            if isinstance(child, _Node)
        ]
        pending_label = None
        for child in children:
            if child.tag == "dt":
                pending_label = _clean(child).rstrip(":").lower()
            elif child.tag == "dd" and pending_label:
                fields[pending_label] = _clean(child)
                pending_label = None

    inventory_table = row.first("table", "inventory-table")

    return {
        "record_type": "collection_description",
        "title": _clean(title_link) if title_link else "",
        "formal_title": fields.get("formal title", ""),
        "extent": fields.get("extent", ""),
        "date_range": fields.get("date range", ""),
        "abstract": fields.get("abstract", ""),
        "repository": fields.get("repository", ""),
        "collection_call_number": fields.get("collection call no", ""),
        "collection_url": (
            _absolute(title_link.attrs.get("href")) if title_link else None
        ),
        "inventory": (
            _parse_inventory(inventory_table) if inventory_table else []
        ),
        "research_role": "LEAD_NOT_VERIFIED_EVIDENCE",
    }


class RiamcoAdapter:
    """Read-only, one-page-at-a-time adapter for RIAMCO catalogue searches."""

    name = "RIAMCO"

    def __init__(self, rows=10, page=1, timeout=30, session=None):
        if not 1 <= rows <= 100:
            raise ValueError("rows must be between 1 and 100")
        if page < 1:
            raise ValueError("page must be at least 1")
        self.rows = rows
        self.page = page
        self.timeout = timeout
        self.session = session or requests.Session()

    def search(self, route: ResearchRoute) -> RepositoryResponse:
        try:
            response = self.session.get(
                SEARCH_URL,
                params={
                    "q": route.query,
                    "rows": self.rows,
                    "page": self.page,
                },
                timeout=self.timeout,
            )
        except requests.RequestException:
            raise

        if response.status_code in (401, 403, 429):
            raise RepositoryInaccessible(
                f"RIAMCO access returned HTTP {response.status_code}"
            )
        response.raise_for_status()

        parser = _TreeParser()
        parser.feed(response.text)
        parser.close()
        root = parser.root

        stats = root.first("div", "results-stats")
        results_container = root.first("div", element_id="search-results")

        if stats is None or results_container is None:
            raise ValueError(
                "RIAMCO response did not contain its expected search results"
            )

        no_results = any(
            "no results were found" in _clean(node).lower()
            for node in stats.find_all("h3")
        )

        if no_results:
            return RepositoryResponse(
                records=[],
                complete=True,
                limitations=[],
                metadata={
                    "catalogue": self.name,
                    "query": route.query,
                    "page": self.page,
                    "rows_per_page": self.rows,
                    "total_matches": 0,
                    "total_collections": 0,
                    "next_page_url": None,
                },
            )

        totals = root.find_all(element_id="search-total-matching")
        page_starts = root.find_all(element_id="search-page-start")
        page_ends = root.find_all(element_id="search-page-end")

        total_matches = _integer(totals[0]) if totals else None
        total_collections = _integer(totals[1]) if len(totals) > 1 else None
        page_start = _integer(page_starts[0]) if page_starts else None
        page_end = _integer(page_ends[0]) if page_ends else None

        pagination = root.first("div", "pagination-top")
        next_url = None
        if pagination:
            for link in pagination.find_all("a"):
                if "next" in _clean(link).lower():
                    next_url = _absolute(link.attrs.get("href"))
                    break

        rows = results_container.find_all("div", "result-row")
        records = [_parse_record(row) for row in rows]

        metadata = {
            "catalogue": self.name,
            "query": route.query,
            "page": self.page,
            "rows_per_page": self.rows,
            "page_start": page_start,
            "page_end": page_end,
            "total_matches": total_matches,
            "total_collections": total_collections,
            "total_pages": (
                ceil(total_collections / self.rows)
                if total_collections is not None else None
            ),
            "next_page_url": next_url,
        }

        limitations = []
        if next_url:
            limitations.append(
                "Additional catalogue pages remain; this execution retrieved "
                "only the requested page."
            )
        elif (
            total_collections is not None
            and page_end is not None
            and page_end < total_collections
        ):
            limitations.append(
                "More collections are reported, but no next-page link was found."
            )

        complete = not limitations

        return RepositoryResponse(
            records=records,
            complete=complete,
            limitations=limitations,
            metadata=metadata,
        )
