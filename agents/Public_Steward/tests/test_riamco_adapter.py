import requests
import pytest

from agents.Public_Steward.riamco_adapter import RiamcoAdapter
from agents.Public_Steward.research_engine import (
    RepositoryInaccessible,
    ResearchRoute,
    RouteStatus,
    execute_route,
)


RESULTS_HTML = """
<div class="results-stats">
  <span id="search-total-matching">4064</span>
  matches found in
  <span id="search-total-matching">354</span>
  collections
</div>
<div class="pagination-top">
  <span id="search-page-start"><b>1</b></span>
  <span id="search-page-end"><b>10</b></span>
  of
  <span id="search-page-end"><b>354</b></span>
  <a href="https://www.riamco.org/search?&amp;q=Greene&amp;rows=10&amp;page=2">
    <span class="chevron-nav-title">Next ?</span>
  </a>
</div>
<div id="search-results">
  <div class="result-row">
    <div class="result-title">
      <a href="/render?eadid=US-RNR-ms576">Green (William) letter</a>
    </div>
    <dl>
      <dt>Formal title: </dt>
      <dd>William <em>Greene</em> letter</dd>
      <dt>Extent:</dt>
      <dd>0.01 linear feet (1 folder)</dd>
      <dt>Date range:</dt>
      <dd>1784</dd>
      <dt>Abstract:</dt>
      <dd>Letter from Governor William Greene.</dd>
      <dt>Repository:</dt>
      <dd>Redwood Library and Athenaeum</dd>
      <dt>Collection call no:</dt>
      <dd>RLC.Ms.576</dd>
    </dl>
    <table class="inventory-table" id="inv_US-RNR-ms576">
      <tr id="inv_item_ref15">
        <td class="inv-level">File</td>
        <td class="inv-container">
          <a href="/render?eadid=US-RNR-ms576&amp;view=inventory#ref15">
            Manuscripts Box 2
          </a>
        </td>
        <td class="inv-scope">Letter to William Davis</td>
        <td class="inv-date">1784 Mar 15</td>
      </tr>
    </table>
  </div>
</div>
"""

NO_RESULTS_HTML = """
<div class="results-stats">
  <div class="facet-breadcrumbs">
    <h3>No results were found</h3>
  </div>
</div>
<div>
  <h3>We are sorry, no results matched your search.</h3>
</div>
<div id="search-results"></div>
"""


class FakeResponse:
    def __init__(self, html, status_code=200):
        self.text = html
        self.status_code = status_code
        self.url = "https://www.riamco.org/search"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


def make_route(query="Greene"):
    return ResearchRoute(
        research_question="Locate relevant historical collections",
        repository="RIAMCO",
        query=query,
        access_method="RIAMCO online catalogue search",
        rationale="Test the repository-specific catalogue adapter.",
    )


def test_parses_collection_description_and_inventory():
    session = FakeSession(FakeResponse(RESULTS_HTML))
    adapter = RiamcoAdapter(session=session)

    result = adapter.search(make_route())

    assert len(result.records) == 1
    record = result.records[0]

    assert record["title"] == "Green (William) letter"
    assert record["formal_title"] == "William Greene letter"
    assert record["extent"] == "0.01 linear feet (1 folder)"
    assert record["date_range"] == "1784"
    assert record["repository"] == "Redwood Library and Athenaeum"
    assert record["collection_call_number"] == "RLC.Ms.576"
    assert record["collection_url"] == (
        "https://www.riamco.org/render?eadid=US-RNR-ms576"
    )
    assert record["research_role"] == "LEAD_NOT_VERIFIED_EVIDENCE"

    assert len(record["inventory"]) == 1
    item = record["inventory"][0]
    assert item["level"] == "File"
    assert item["container"] == "Manuscripts Box 2"
    assert item["scope"] == "Letter to William Davis"
    assert item["date"] == "1784 Mar 15"
    assert item["inventory_row_id"] == "inv_item_ref15"
    assert "view=inventory" in item["url"]


def test_pagination_is_preserved_as_incomplete():
    session = FakeSession(FakeResponse(RESULTS_HTML))
    adapter = RiamcoAdapter(session=session)

    result = adapter.search(make_route())

    assert result.complete is False
    assert result.metadata["total_matches"] == 4064
    assert result.metadata["total_collections"] == 354
    assert result.metadata["page_start"] == 1
    assert result.metadata["page_end"] == 10
    assert result.metadata["total_pages"] == 36
    assert result.metadata["next_page_url"].endswith("page=2")
    assert result.limitations


def test_no_results_is_a_completed_search():
    session = FakeSession(FakeResponse(NO_RESULTS_HTML))
    adapter = RiamcoAdapter(session=session)

    result = adapter.search(make_route("zzzz-no-such-term"))

    assert result.records == []
    assert result.complete is True
    assert result.metadata["total_matches"] == 0
    assert result.metadata["total_collections"] == 0
    assert result.metadata["next_page_url"] is None

    outcome = execute_route(make_route("zzzz-no-such-term"), adapter)
    assert outcome.status == RouteStatus.SEARCHED_NO_RESULTS
    assert outcome.attempted is True


def test_unexpected_html_is_not_misreported_as_no_results():
    session = FakeSession(FakeResponse("<html><body>Maintenance</body></html>"))
    adapter = RiamcoAdapter(session=session)

    with pytest.raises(ValueError, match="expected search results"):
        adapter.search(make_route())


def test_access_denied_is_reported_as_inaccessible():
    session = FakeSession(FakeResponse("Forbidden", status_code=403))
    adapter = RiamcoAdapter(session=session)

    with pytest.raises(RepositoryInaccessible):
        adapter.search(make_route())


def test_search_uses_observed_riamco_parameters():
    session = FakeSession(FakeResponse(NO_RESULTS_HTML))
    adapter = RiamcoAdapter(rows=10, page=2, session=session)

    adapter.search(make_route())

    url, kwargs = session.calls[0]
    assert url == "https://www.riamco.org/search"
    assert kwargs["params"] == {"q": "Greene", "rows": 10, "page": 2}
    assert kwargs["timeout"] == 30
