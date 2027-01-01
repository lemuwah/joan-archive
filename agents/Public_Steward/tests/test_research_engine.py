from agents.Public_Steward.research_engine import (
    RepositoryInaccessible,
    RepositoryResponse,
    ResearchRoute,
    RouteStatus,
    execute_route,
    not_attempted,
)


class FakeRepository:
    name = "Test Repository"

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def search(self, route):
        if self.error:
            raise self.error
        return self.response


def make_route():
    return ResearchRoute(
        research_question="What records document this property?",
        repository="Test Repository",
        query="Quidnessett land evidence",
        access_method="catalogue search",
        rationale="Follow the property trail from the anchor deed.",
        parent_event_id="QEV-000005",
    )


def test_completed_search_with_no_results_is_explicit():
    result = execute_route(
        make_route(),
        FakeRepository(RepositoryResponse(records=[], complete=True)),
    )
    assert result.status == RouteStatus.SEARCHED_NO_RESULTS
    assert result.attempted is True
    assert result.error is None


def test_inaccessible_repository_is_not_no_results():
    result = execute_route(
        make_route(),
        FakeRepository(error=RepositoryInaccessible("Login required")),
    )
    assert result.status == RouteStatus.INACCESSIBLE
    assert result.attempted is True
    assert result.error == "Login required"


def test_incomplete_search_preserves_returned_records():
    record = {"title": "Land Evidence Book", "record_id": "LE-1"}
    result = execute_route(
        make_route(),
        FakeRepository(
            RepositoryResponse(
                records=[record],
                complete=False,
                limitations=["Only first catalogue page was accessible"],
            )
        ),
    )
    assert result.status == RouteStatus.INCOMPLETE
    assert result.records == [record]
    assert result.limitations == ["Only first catalogue page was accessible"]


def test_results_found_are_leads_not_verified_evidence():
    result = execute_route(
        make_route(),
        FakeRepository(RepositoryResponse(records=[{"title": "Possible record"}])),
    )
    assert result.status == RouteStatus.RESULTS_FOUND
    assert result.records == [{"title": "Possible record"}]
    assert "evidence_status" not in result.to_dict()


def test_failed_request_is_not_no_results():
    result = execute_route(
        make_route(),
        FakeRepository(error=TimeoutError("Request timed out")),
    )
    assert result.status == RouteStatus.FAILED
    assert "TimeoutError" in result.error


def test_unattempted_route_is_not_a_search_failure():
    result = not_attempted(make_route(), "Repository visit not yet arranged")
    assert result.status == RouteStatus.NOT_ATTEMPTED
    assert result.attempted is False
    assert result.limitations == ["Repository visit not yet arranged"]


def test_repository_and_adapter_must_match():
    adapter = FakeRepository(RepositoryResponse())
    adapter.name = "Different Repository"

    try:
        execute_route(make_route(), adapter)
    except ValueError as error:
        assert "does not match" in str(error)
    else:
        raise AssertionError("Mismatched repository adapter was accepted")


def test_route_requires_a_rationale():
    try:
        ResearchRoute(
            research_question="Question",
            repository="Test Repository",
            query="query",
            access_method="catalogue",
            rationale="",
        )
    except ValueError as error:
        assert "rationale" in str(error)
    else:
        raise AssertionError("Route without rationale was accepted")
