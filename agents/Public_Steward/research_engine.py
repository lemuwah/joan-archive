"""Independent, read-only repository research execution for Public Steward.

The engine executes an explicitly selected repository route and preserves
its outcome. It does not choose the research agenda, verify historical
claims, promote evidence, or write to the Quest.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Protocol
from uuid import uuid4


class RouteStatus(str, Enum):
    NOT_ATTEMPTED = "NOT_ATTEMPTED"
    INACCESSIBLE = "INACCESSIBLE"
    INCOMPLETE = "INCOMPLETE"
    SEARCHED_NO_RESULTS = "SEARCHED_NO_RESULTS"
    RESULTS_FOUND = "RESULTS_FOUND"
    FAILED = "FAILED"


class RepositoryInaccessible(Exception):
    """The repository or requested collection could not be accessed."""


@dataclass(frozen=True)
class ResearchRoute:
    """One research question's proposed route into one repository."""

    research_question: str
    repository: str
    query: str
    access_method: str
    rationale: str
    parent_event_id: str | None = None
    route_id: str = field(default_factory=lambda: f"ROUTE-{uuid4().hex[:12]}")

    def __post_init__(self) -> None:
        for name in (
            "research_question",
            "repository",
            "query",
            "access_method",
            "rationale",
        ):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be empty")


@dataclass
class RepositoryResponse:
    """A repository adapter's account of the response it actually received."""

    records: list[dict[str, Any]] = field(default_factory=list)
    complete: bool = True
    limitations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class RepositoryAdapter(Protocol):
    """Repository-specific access; different catalogues need different adapters."""

    name: str

    def search(self, route: ResearchRoute) -> RepositoryResponse:
        ...


@dataclass
class RouteResult:
    """Traceable outcome of one attempted or unattempted research route."""

    route_id: str
    repository: str
    research_question: str
    query: str
    access_method: str
    rationale: str
    status: RouteStatus
    attempted: bool
    recorded_at: str
    records: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    parent_event_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["status"] = self.status.value
        return result


def not_attempted(route: ResearchRoute, reason: str) -> RouteResult:
    """Record a route that was considered but not actually attempted."""
    if not reason.strip():
        raise ValueError("A reason is required for an unattempted route")

    return RouteResult(
        route_id=route.route_id,
        repository=route.repository,
        research_question=route.research_question,
        query=route.query,
        access_method=route.access_method,
        rationale=route.rationale,
        status=RouteStatus.NOT_ATTEMPTED,
        attempted=False,
        recorded_at=datetime.now(timezone.utc).isoformat(),
        limitations=[reason],
        parent_event_id=route.parent_event_id,
    )


def execute_route(
    route: ResearchRoute,
    adapter: RepositoryAdapter,
) -> RouteResult:
    """Execute one selected route and preserve its actual outcome.

    Adapter-specific code owns authentication, access methods, request
    retries, pagination, and interpretation of repository responses.
    An empty response is SEARCHED_NO_RESULTS only when the adapter reports
    a completed search. Incomplete and inaccessible routes stay distinct.
    """
    if adapter.name != route.repository:
        raise ValueError(
            f"Route repository {route.repository!r} does not match "
            f"adapter {adapter.name!r}"
        )

    recorded_at = datetime.now(timezone.utc).isoformat()

    def result(
        status: RouteStatus,
        *,
        records: list[dict[str, Any]] | None = None,
        limitations: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> RouteResult:
        return RouteResult(
            route_id=route.route_id,
            repository=route.repository,
            research_question=route.research_question,
            query=route.query,
            access_method=route.access_method,
            rationale=route.rationale,
            status=status,
            attempted=True,
            recorded_at=recorded_at,
            records=records or [],
            limitations=limitations or [],
            metadata=metadata or {},
            error=error,
            parent_event_id=route.parent_event_id,
        )

    try:
        response = adapter.search(route)
        if not isinstance(response, RepositoryResponse):
            raise TypeError(
                "Repository adapters must return RepositoryResponse"
            )

        if not response.complete:
            return result(
                RouteStatus.INCOMPLETE,
                records=response.records,
                limitations=response.limitations,
                metadata=response.metadata,
            )

        if response.records:
            return result(
                RouteStatus.RESULTS_FOUND,
                records=response.records,
                limitations=response.limitations,
                metadata=response.metadata,
            )

        return result(
            RouteStatus.SEARCHED_NO_RESULTS,
            limitations=response.limitations,
            metadata=response.metadata,
        )

    except RepositoryInaccessible as error:
        return result(
            RouteStatus.INACCESSIBLE,
            error=str(error) or "Repository access was unavailable",
        )
    except Exception as error:
        return result(
            RouteStatus.FAILED,
            error=f"{type(error).__name__}: {error}",
        )
