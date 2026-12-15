"""Unit tests of the public decisions (spec 000926) (no database).

They cover the list over a fake session: the fields of a motion and of an election,
the decisions that stay out (internal TOP; the visibility of a protocol is the
rule of `visible_rows`, tested with the protocol list), the search, the page cut, and the route
without a session.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from datetime import date as _date
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.protocol.public import (
    CircularRow,
    PublicDecision,
    PublicFilter,
    PublicSnapshot,
    PublicTop,
)
from app.modules.protocol.public_decisions import (
    get_public_decision,
    last_results,
    list_public_decisions,
)
from app.modules.protocol.public_router import get_public_protocol_service
from app.settings import get_settings
from app.shared import antiabuse
from app.shared.errors import NotFoundError
from app.shared.ratelimit import InMemoryRateLimiter

PID = uuid.uuid4()
GID = uuid.uuid4()


def _snapshot() -> PublicSnapshot:
    return PublicSnapshot(
        tops=[
            PublicTop(
                number=1,
                title="Sommerfest",
                decisions=[
                    PublicDecision(
                        question="Zuschuss Sommerfest", counts={"ja": 5, "nein": 1}, result="passed"
                    ),
                    PublicDecision(
                        question="Wahl Vorsitz",
                        kind="election",
                        result="elected",
                        elected=["Erika Musterfrau"],
                        otherCandidates=1,
                    ),
                ],
            ),
            PublicTop(
                number=2,
                title="Personal",
                nonPublic=True,
                decisions=[PublicDecision(question="Intern", result="passed")],
            ),
        ],
    )


def _row() -> tuple[Any, Any, Any]:
    protocol = SimpleNamespace(
        id=PID, public_content=_snapshot().model_dump(mode="json", by_alias=True)
    )
    meeting = SimpleNamespace(
        title="6. Sitzung", date=_date(2026, 11, 3), created_at=datetime(2026, 10, 1, tzinfo=UTC)
    )
    gremium = SimpleNamespace(id=GID, name="StuPa", slug="stupa")
    return protocol, meeting, gremium


class _Rows:
    """Stand-in for `PublicProtocolService`: answers `visible_rows` and keeps the filter."""

    def __init__(self, rows: list[Any], circular: list[Any] | None = None) -> None:
        self.rows = rows
        self.circular = circular or []
        self.filters: list[PublicFilter] = []

        self.counted: list[uuid.UUID] = []

    async def circular_rows(self, _flt: PublicFilter) -> list[Any]:
        return [row for row, _view in self.circular]

    async def circular_view(self, vote_id: uuid.UUID) -> Any:
        self.counted.append(vote_id)
        return next(view for row, view in self.circular if row.vote_id == vote_id)

    async def visible_rows(self, flt: PublicFilter) -> list[Any]:
        self.filters.append(flt)
        return list(self.rows)

    async def visible(self, protocol_id: uuid.UUID) -> Any:
        for row in self.rows:
            if row[0].id == protocol_id:
                return row
        raise NotFoundError("protocol not found")

    async def circular_row(self, vote_id: uuid.UUID) -> Any:
        return next((row for row, _view in self.circular if row.vote_id == vote_id), None)


def _service(rows: list[Any], circular: list[Any] | None = None) -> Any:
    return _Rows(rows, circular)


def _circular(question: str, closed_at: datetime | None, **over: Any) -> tuple[Any, Any]:
    """A closed circular vote of the public Gremium: its row and its counted view."""
    gremium: Any = SimpleNamespace(id=GID, name="StuPa", slug="stupa")
    row = CircularRow(uuid.uuid4(), question, closed_at, gremium)
    view = SimpleNamespace(
        result=over.get("result", "passed"),
        tally=SimpleNamespace(counts=over.get("counts", {"yes": 5, "no": 1})),
        majority_rule="simple",
    )
    return row, view


async def test_list_holds_the_public_decisions_only() -> None:
    svc = _service([_row()])
    page = await list_public_decisions(svc, PublicFilter(), limit=20, offset=0)
    assert page.total == 2
    motion, election = page.items
    assert motion.question == "Zuschuss Sommerfest"
    assert motion.date == _date(2026, 11, 3)
    assert motion.semester == "ws-2026"
    assert motion.meeting_title == "6. Sitzung"
    assert motion.result == "passed"
    assert motion.counts == {"ja": 5, "nein": 1}
    assert motion.protocol_id == PID
    assert motion.id == f"{PID}-1"
    assert motion.majority_rule == "simple"
    assert election.id == f"{PID}-2"
    assert election.kind == "election"
    assert election.question == "Wahl Vorsitz"
    assert election.date == _date(2026, 11, 3)
    assert election.meeting_title is None
    assert election.result is None
    assert election.counts == {}
    assert election.elected == ["Erika Musterfrau"]
    assert election.majority_rule is None
    dumped = page.model_dump_json(by_alias=True)
    assert "Intern" not in dumped


async def test_list_holds_the_circular_votes_of_a_public_gremium() -> None:
    """(spec 000949): a circular decision shows from its close, by its day.

    The vote of 20.11. stands in front of the decisions of the meeting of 03.11., the
    vote of 20.10. after them. A vote without the time of its close stays out.
    """
    circular = [
        _circular("Lastenanhänger beschaffen", datetime(2026, 11, 20, 23, 30, tzinfo=UTC)),
        _circular("Beamer ersetzen", datetime(2026, 10, 20, 9, 0, tzinfo=UTC), result="rejected"),
        _circular("Ohne Ende", None),
    ]
    page = await list_public_decisions(
        _service([_row()], circular), PublicFilter(), limit=20, offset=0
    )
    assert [d.question for d in page.items] == [
        "Lastenanhänger beschaffen",
        "Zuschuss Sommerfest",
        "Wahl Vorsitz",
        "Beamer ersetzen",
    ]
    first = page.items[0]
    assert first.id == str(circular[0][0].vote_id)
    assert first.kind == "circular"
    assert first.date == _date(2026, 11, 21)
    assert first.protocol_id is None
    assert first.meeting_title is None
    assert first.result == "passed"
    assert first.counts == {"yes": 5, "no": 1}


async def test_list_filters_the_circular_votes_by_day_and_question() -> None:
    """(spec 000949): the semester, the year and the search apply."""
    circular = [
        _circular("Lastenanhänger beschaffen", datetime(2026, 11, 20, 12, 0, tzinfo=UTC)),
        _circular("Beamer ersetzen", datetime(2026, 6, 2, 9, 0, tzinfo=UTC)),
    ]
    svc = _service([], circular)

    async def questions(flt: PublicFilter) -> list[str | None]:
        page = await list_public_decisions(svc, flt, limit=20, offset=0)
        return [d.question for d in page.items]

    assert await questions(PublicFilter(semester="ss-2026")) == ["Beamer ersetzen"]
    assert await questions(PublicFilter(year=2026)) == [
        "Lastenanhänger beschaffen",
        "Beamer ersetzen",
    ]
    assert await questions(PublicFilter(year=2025)) == []
    assert await questions(PublicFilter(q=" BEAMER ")) == ["Beamer ersetzen"]


async def test_list_counts_only_the_circular_votes_of_the_page() -> None:
    """The count of a vote costs queries, so a vote outside the page is not counted."""
    circular = [
        _circular("Lastenanhänger beschaffen", datetime(2026, 11, 20, 12, 0, tzinfo=UTC)),
        _circular("Beamer ersetzen", datetime(2026, 10, 20, 9, 0, tzinfo=UTC), result="rejected"),
    ]
    svc = _service([_row()], circular)
    page = await list_public_decisions(svc, PublicFilter(), limit=1, offset=3)
    assert page.total == 4
    assert [(d.question, d.result) for d in page.items] == [("Beamer ersetzen", "rejected")]
    assert svc.counted == [circular[1][0].vote_id]


async def test_list_searches_the_question_and_cuts_the_page() -> None:
    svc = _service([_row(), _row()])
    hits = await list_public_decisions(svc, PublicFilter(q="SOMMERFEST"), limit=20, offset=0)
    assert [d.question for d in hits.items] == ["Zuschuss Sommerfest"] * 2
    page = await list_public_decisions(svc, PublicFilter(), limit=1, offset=3)
    assert page.total == 4
    assert [d.question for d in page.items] == ["Wahl Vorsitz"]
    assert (page.limit, page.offset) == (1, 3)


def test_a_repeated_vote_shows_its_last_result_only() -> None:
    """(spec 000945): one question on one TOP gives one row."""
    first = PublicDecision(question="Zuschuss", counts={"ja": 2, "nein": 3}, result="rejected")
    again = PublicDecision(question="Zuschuss", counts={"ja": 4, "nein": 1}, result="passed")
    other = PublicDecision(question="Vertagung", counts={"ja": 5}, result="passed")
    round_one = PublicDecision(question="Wahl Vorsitz", kind="election", round=1)
    round_two = PublicDecision(question="Wahl Vorsitz", kind="election", round=2)
    unnamed = PublicDecision(counts={"ja": 1}, result="passed")
    kept = last_results([first, round_one, other, again, unnamed, round_two, unnamed])
    assert kept == [other, again, unnamed, round_two, unnamed]


async def test_list_without_a_public_protocol_is_empty() -> None:
    svc = _service([])
    page = await list_public_decisions(svc, PublicFilter(), limit=20, offset=0)
    assert page.items == [] and page.total == 0


@pytest.fixture
def client() -> Iterator[TestClient]:
    app: FastAPI = create_app(get_settings())
    app.dependency_overrides[get_public_protocol_service] = lambda: _service([_row()])
    app.dependency_overrides[antiabuse.get_rate_limiter] = InMemoryRateLimiter
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_route_needs_no_session(client: TestClient) -> None:
    res = client.get("/api/public/decisions", params={"gremium": [str(GID)], "q": " wahl "})
    assert res.status_code == 200
    assert res.headers["X-Robots-Tag"] == "noindex"
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0] == {
        "id": f"{PID}-2",
        "protocolId": str(PID),
        "gremium": {"id": str(GID), "name": "StuPa", "slug": "stupa"},
        "date": "2026-11-03",
        "semester": "ws-2026",
        "kind": "election",
        "question": "Wahl Vorsitz",
        "meetingTitle": None,
        "result": None,
        "counts": {},
        "majorityRule": None,
        "elected": ["Erika Musterfrau"],
    }
    assert client.get("/api/public/decisions", params={"semester": "x"}).status_code == 422
    assert client.get("/api/public/decisions", params={"limit": 51}).status_code == 422
    assert client.get("/api/public/decisions?q=%00").status_code == 422


async def test_one_decision_of_a_protocol_by_its_id() -> None:
    """(spec 003503): `<protocol id>-<position>` reads one public decision."""
    svc = _service([_row()])
    motion = await get_public_decision(svc, f"{PID}-1")
    assert motion.question == "Zuschuss Sommerfest"
    election = await get_public_decision(svc, f"{PID}-2")
    assert election.elected == ["Erika Musterfrau"]
    for missing in (f"{PID}-3", f"{uuid.uuid4()}-1", "x-1", "nope"):
        with pytest.raises(NotFoundError):
            await get_public_decision(svc, missing)


async def test_one_circular_decision_by_its_vote_id() -> None:
    """(spec 003503): the ID of a circular decision is the ID of its vote."""
    circular = [_circular("Beamer ersetzen", datetime(2026, 10, 20, 9, 0, tzinfo=UTC))]
    svc = _service([], circular)
    vote_id = circular[0][0].vote_id
    found = await get_public_decision(svc, str(vote_id))
    assert (found.id, found.question, found.result) == (str(vote_id), "Beamer ersetzen", "passed")
    assert found.majority_rule == "simple"
    with pytest.raises(NotFoundError):
        await get_public_decision(svc, str(uuid.uuid4()))


def test_route_reads_one_decision(client: TestClient) -> None:
    res = client.get(f"/api/public/decisions/{PID}-1")
    assert res.status_code == 200
    assert res.json()["question"] == "Zuschuss Sommerfest"
    assert client.get(f"/api/public/decisions/{PID}-9").status_code == 404
    assert client.get("/api/public/decisions/NOT-AN-ID").status_code == 422
