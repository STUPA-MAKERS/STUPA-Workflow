"""Coverage tests for the live-vote and meeting module.

The tests drive the four service and router files against DB-free fakes to about
100 % line and branch coverage. They cover every cursor, search, RBAC, tally,
attendance and agenda item path. They also cover the REST router: fail-closed auth,
problem+json, the background mail, and the vote and agenda control. The WS paths stay
in the existing WS suite. This file covers only the ``_authorize`` and ``_serve``
branches through slim WS doubles.

pytest-asyncio runs in `auto` mode (pyproject), so an async test needs no explicit marker. A
sync TestClient test stays unmarked.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import get_current_principal
from app.main import create_app
from app.modules.auth.principal import Principal
from app.modules.flow.dispatch import NullActionDispatcher
from app.modules.gremien import gremium_roles as gremium_roles_mod
from app.modules.livevote import router as router_mod
from app.modules.livevote.broker import InMemoryBroker
from app.modules.livevote.connection import (
    WS_FORBIDDEN,
    WS_NOT_FOUND,
    WS_UNAUTHENTICATED,
)
from app.modules.livevote.locks import InMemoryLocker
from app.modules.livevote.router import (
    _authorize,
    _serve,
    get_agenda_service,
    get_attendance_service,
    get_broker_rest,
    get_broker_ws,
    get_locker_ws,
    get_meeting_service,
    get_meeting_service_ws,
    get_voting_service,
    get_voting_service_ws,
)
from app.modules.livevote.service import BrokerPublisher, MeetingService, meeting_channel
from app.modules.livevote.service import handover as handover_mod
from app.modules.livevote.service import lifecycle as lifecycle_mod
from app.modules.livevote.service.paging import (
    _decode_cursor,
    _decode_offset,
    _encode_cursor,
    _encode_offset,
)
from app.modules.meetings import rules as permissions_mod
from app.modules.meetings.agenda_service import AgendaService, title_of
from app.modules.meetings.attendance_service import AttendanceService
from app.modules.meetings.models import Meeting
from app.modules.meetings.present import Present
from app.shared.errors import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationProblem,
)
from tests._support.principals import ROOT_TEAM_PERMISSIONS, patch_held
from tests.unit.conftest import Presence


class _Scalars:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return list(self._rows)


class _Result:
    """Result double that serves a row list.

    It supports ``scalar_one_or_none``, ``scalars().all()``, ``all()`` and ``first()``.
    """

    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def scalar_one_or_none(self) -> Any:
        return self._rows[0] if self._rows else None

    def tuples(self) -> Any:
        return self

    def scalars(self) -> _Scalars:
        return _Scalars(self._rows)

    def all(self) -> list[Any]:
        return list(self._rows)

    def first(self) -> Any:
        return self._rows[0] if self._rows else None


def res(*rows: Any) -> _Result:
    return _Result(list(rows))


class _Bind:
    class dialect:
        name = "sqlite"


class _QueueSession:
    """``AsyncSession`` double with one FIFO queue per access kind.

    ``execute(stmt)`` gives the next ``_Result`` from ``executes``, empty by default.
    ``scalars(stmt)`` gives the next ``_Scalars`` from ``scalars_q``, empty by default.
    ``scalar(stmt)`` gives the next value from ``scalar_q``, ``None`` by default.
    ``get(model, id)`` gives the next value from ``get_q``, ``None`` by default.
    """

    def __init__(
        self,
        *,
        executes: list[_Result] | None = None,
        scalars_q: list[list[Any]] | None = None,
        scalar_q: list[Any] | None = None,
        get_q: list[Any] | None = None,
        bind: bool = False,
    ) -> None:
        self.executes = list(executes or [])
        self.scalars_q = list(scalars_q or [])
        self.scalar_q = list(scalar_q or [])
        self.get_q = list(get_q or [])
        self.added: list[Any] = []
        self.deleted: list[Any] = []
        self.committed = 0
        self.flushed = 0
        self.bind = _Bind if bind else None
        self.last_statement: Any = None

    async def execute(self, _stmt: Any) -> _Result:
        self.last_statement = _stmt
        return self.executes.pop(0) if self.executes else _Result([])

    async def scalars(self, _stmt: Any) -> _Scalars:
        return _Scalars(self.scalars_q.pop(0) if self.scalars_q else [])

    async def scalar(self, _stmt: Any) -> Any:
        return self.scalar_q.pop(0) if self.scalar_q else None

    async def get(self, _model: Any, _ident: Any, **_kwargs: Any) -> Any:
        return self.get_q.pop(0) if self.get_q else None

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def delete(self, obj: Any) -> None:
        self.deleted.append(obj)

    async def flush(self) -> None:
        self.flushed += 1
        for obj in self.added:
            if getattr(obj, "created_at", None) is None:
                obj.created_at = datetime(2026, 6, 8, tzinfo=UTC)

    async def commit(self) -> None:
        self.committed += 1


@pytest.fixture(autouse=True)
def audit_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Capture the audit writes of the meeting, agenda and voting services.

    The real ``record`` runs two statements (the chain lock and the previous hash).
    They would consume the FIFO results of ``_QueueSession``.
    """
    import app.modules.meetings.agenda_service as agenda_mod
    import app.modules.meetings.attendance_service as attendance_mod
    import app.modules.voting.service.cast as voting_cast_mod
    import app.modules.voting.service.close as voting_close_mod
    import app.modules.voting.service.create as voting_create_mod
    import app.modules.voting.service.delete as voting_delete_mod

    calls: list[dict[str, Any]] = []

    async def _record(_session: Any, **kw: Any) -> None:
        calls.append(kw)

    for mod in (
        agenda_mod,
        attendance_mod,
        lifecycle_mod,
        voting_cast_mod,
        voting_close_mod,
        voting_create_mod,
        voting_delete_mod,
    ):
        monkeypatch.setattr(mod, "audit_record", _record)
    return calls


def _principal(*perms: str, roles: list[str] | None = None, sub: str = "p") -> Principal:
    """A principal; the role ``admin`` holds the team permissions in the root team."""
    roles = roles or []
    root = set(ROOT_TEAM_PERMISSIONS) if "admin" in roles else set()
    return Principal(sub=sub, permissions=set(perms) | root, roles=roles)


async def _queued_ids(session: Any, *_a: Any, **_k: Any) -> set[Any]:
    """Read team ids from one queued result: ids or ``(team_id, role)`` rows."""
    rows = (await session.execute(None)).all()
    return {row[0] if isinstance(row, tuple) else row for row in rows}


@pytest.fixture(autouse=True)
def _queued_teams(monkeypatch: pytest.MonkeyPatch) -> None:
    """The member and the pool teams of the caller each come from one queued result."""
    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _queued_ids)
    monkeypatch.setattr(permissions_mod, "substitute_gremien_for_sub", _queued_ids)


def _admin() -> Principal:
    return Principal(sub="mgr", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))


def _patch_gids(monkeypatch: pytest.MonkeyPatch, fake: Any) -> None:
    """Patch the sub-based gremium lookup at both call sites.

    `held_gremium_ids` in `app.modules.auth.policy` calls it for the scope-capped
    paths. The permissions module imports it for the vote.cast roster.
    """
    monkeypatch.setattr(gremium_roles_mod, "gremium_ids_with_permission", fake)
    patch_held(monkeypatch, fake)
    monkeypatch.setattr(permissions_mod, "gremium_ids_with_permission", fake)


def _meeting(*, status: str = "planned", gremium_id: UUID | None = None) -> Meeting:
    m = Meeting(gremium_id=gremium_id or uuid4(), title="GV")
    m.id = uuid4()
    m.status = status
    m.date = None
    m.start_time = None
    m.end_time = None
    m.closed_at = None
    m.active_application_id = None
    m.protokollant_id = None
    m.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    return m


def test_encode_decode_cursor_roundtrip() -> None:
    ts = datetime(2026, 6, 16, 18, 30)
    mid = uuid4()
    cur = _encode_cursor(ts, mid)
    assert _decode_cursor(cur) == (ts, mid)


def test_decode_cursor_empty_is_none() -> None:
    assert _decode_cursor(None) is None
    assert _decode_cursor("") is None


def test_decode_cursor_invalid_raises() -> None:
    with pytest.raises(BadRequestError):
        _decode_cursor("not-valid-base64-!@#")


def test_encode_decode_offset_roundtrip() -> None:
    assert _decode_offset(_encode_offset(40)) == 40


def test_decode_offset_empty_is_zero() -> None:
    assert _decode_offset(None) == 0
    assert _decode_offset("") == 0


def test_decode_offset_wrong_tag_raises() -> None:
    """Reject an offset cursor without the `o|` tag."""
    bad = _encode_cursor(datetime(2026, 6, 16), uuid4())
    with pytest.raises(BadRequestError):
        _decode_offset(bad)


def test_decode_offset_negative_raises() -> None:
    import base64

    raw = base64.urlsafe_b64encode(b"o|-5").decode()
    with pytest.raises(BadRequestError):
        _decode_offset(raw)


def test_decode_offset_garbage_raises() -> None:
    with pytest.raises(BadRequestError):
        _decode_offset("###not-base64###")


def test_to_out_defaults_votes_none() -> None:
    m = _meeting()
    out = MeetingService._to_out(m)
    assert out.votes == []
    assert out.can_manage is False
    assert out.can_control is False


async def test_can_manage_admin_bypass_and_scope_cap() -> None:
    """Apply the admin bypass of `can_manage` within the scope cap.

    An admin token without `session.manage` in its scope gets no bypass, and the capped
    gremium lookup answers the empty set without a query.
    """
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_manage(uuid4(), _admin()) is True
    read_admin = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"application.read"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert await svc.can_manage(uuid4(), read_admin) is False


async def test_can_manage_via_gremium_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    gid = uuid4()

    async def _perms(_s, _sub, _perm, now=None):
        return {gid}

    _patch_gids(monkeypatch, _perms)
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_manage(gid, _principal()) is True
    assert await svc.can_manage(uuid4(), _principal()) is False


async def test_is_protokollant_none_and_match() -> None:
    """Report the protokollant.

    A `protokollant_id` of None gives False without a database query. A set id matches
    `_principal_id`.
    """
    m = _meeting()
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._is_protokollant(m, _principal()) is False
    pid = uuid4()
    m.protokollant_id = pid
    svc2 = MeetingService(_QueueSession(executes=[res(pid)]))  # type: ignore[arg-type]
    assert await svc2._is_protokollant(m, _principal()) is True


async def test_can_write_meeting_loads_the_meeting() -> None:
    m = _meeting()
    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    assert await svc.can_write_meeting(m.id, _admin()) is True
    with pytest.raises(NotFoundError):
        await MeetingService(_QueueSession()).can_write_meeting(uuid4(), _admin())  # type: ignore[arg-type]


async def test_can_write_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    """Grant the write access on three paths.

    The paths: `can_manage` as an admin without a query; no manage permission, but the
    principal is the protokollant; no manage permission and no protokollant, but a
    `protocol.write` role.
    """
    m = _meeting()
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_write(m, _admin()) is True

    async def _no_perm(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _no_perm)
    m.protokollant_id = uuid4()
    svc2 = MeetingService(_QueueSession(executes=[res(m.protokollant_id)]))  # type: ignore[arg-type]
    assert await svc2.can_write(m, _principal()) is True

    gid = m.gremium_id

    async def _write(_s, _sub, perm, now=None):
        return {gid} if perm == "protocol.write" else set()

    _patch_gids(monkeypatch, _write)
    m.protokollant_id = None
    svc3 = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc3.can_write(m, _principal()) is True


async def test_can_manage_votes_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    """Grant the vote management through the protokollant and through the `vote.manage` role."""
    m = _meeting()
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_manage_votes(m, _admin()) is True

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    m.protokollant_id = uuid4()
    svc2 = MeetingService(_QueueSession(executes=[res(m.protokollant_id)]))  # type: ignore[arg-type]
    assert await svc2.can_manage_votes(m, _principal()) is True

    gid = m.gremium_id

    async def _vm(_s, _sub, perm, now=None):
        return {gid} if perm == "vote.manage" else set()

    _patch_gids(monkeypatch, _vm)
    m.protokollant_id = None
    svc3 = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc3.can_manage_votes(m, _principal()) is True


async def test_can_vote_admin_without_membership_is_false() -> None:
    """A management right is not a ballot: `canVote` must match the cast gate.

    The gate admits the gremium roster of the vote and nobody else. An admin without an
    active `vote.cast` membership holds no namespaced group key, so the cast returns
    403. The flag must not promise otherwise, and the quorum does not count them.
    """
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_vote(_meeting(), _principal(roles=["admin"])) is False


async def test_can_vote_agent_token_is_false(monkeypatch: pytest.MonkeyPatch) -> None:
    """Voting stays human, so a scoped OAuth token never sees the flag."""
    m = _meeting()

    async def _cast(_s, _sub, perm, now=None):
        return {m.gremium_id} if perm == "vote.cast" else set()

    _patch_gids(monkeypatch, _cast)
    agent = replace(_principal(), scope_permissions=frozenset({"vote.manage"}))
    svc = MeetingService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    assert await svc.can_vote(m, agent) is False


async def test_can_vote_via_role(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting()
    gid = m.gremium_id

    async def _cast(_s, _sub, perm, now=None):
        return {gid} if perm == "vote.cast" else set()

    _patch_gids(monkeypatch, _cast)
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_vote(m, _principal()) is True


async def test_can_vote_via_delegation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Grant the vote through a voting delegation.

    `_delegated_meeting_ids(voting_only=True)` returns the meeting.
    """
    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    svc = MeetingService(_QueueSession(executes=[res(m.id)]))  # type: ignore[arg-type]
    assert await svc.can_vote(m, _principal()) is True


async def test_can_vote_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    svc = MeetingService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    assert await svc.can_vote(m, _principal()) is False


async def test_is_member_admin_and_member(monkeypatch: pytest.MonkeyPatch) -> None:
    gid = uuid4()
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.is_member(gid, _principal(roles=["admin"])) is True

    async def _members(_s, _sub, now=None):
        return {gid}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    svc2 = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc2.is_member(gid, _principal()) is True
    assert await svc2.is_member(uuid4(), _principal()) is False


async def test_is_participant_member(monkeypatch: pytest.MonkeyPatch) -> None:
    gid = uuid4()

    async def _members(_s, _sub, now=None):
        return {gid}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.is_participant(uuid4(), gid, _principal()) is True


async def test_is_participant_view_all() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.is_participant(uuid4(), uuid4(), _principal("meeting.view", sub="v")) is True


async def test_is_participant_delegation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Admit a delegation recipient as a participant.

    `is_member` is False and `meeting.view` is absent, so `_delegated_meeting_ids`
    decides.
    """
    mid = uuid4()

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _none)
    svc = MeetingService(_QueueSession(executes=[res(mid)]))  # type: ignore[arg-type]
    assert await svc.is_participant(mid, uuid4(), _principal()) is True


async def test_delegated_meeting_ids_voting_only_branch() -> None:
    mid = uuid4()
    svc = MeetingService(_QueueSession(executes=[res(mid)]))  # type: ignore[arg-type]
    assert await svc._delegated_meeting_ids("sub", voting_only=True) == {mid}


async def test_visible_gremium_ids_admin_none() -> None:
    """Return None for an admin.

    An admin token scoped to `read` keeps the view through `meeting.view`.
    """
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._visible_gremium_ids(_principal(roles=["admin"])) is None
    assert await svc._visible_gremium_ids(_principal("meeting.view")) is None
    read_admin = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"meeting.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert await svc._visible_gremium_ids(read_admin) is None


async def test_visible_gremium_ids_member_union_pool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Join the member gremien and the pool gremien.

    `_substitute_pool_gremium_ids` returns the pool gremium.
    """
    mg, pg = uuid4(), uuid4()

    async def _members(_s, _sub, now=None):
        return {mg}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    svc = MeetingService(_QueueSession(executes=[res(pg)]))  # type: ignore[arg-type]
    assert await svc._visible_gremium_ids(_principal()) == {mg, pg}


async def test_get_not_found() -> None:
    svc = MeetingService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc._get(uuid4())


async def test_protocol_id_returns_value() -> None:
    pid = uuid4()
    svc = MeetingService(_QueueSession(executes=[res(pid)]))  # type: ignore[arg-type]
    assert await svc._protocol_id(uuid4()) == pid


async def test_name_for_none_and_value() -> None:
    """Resolve a name.

    A `display_name` of None falls back to the email. A row of None gives None.
    """
    assert await MeetingService._name_for(_QueueSession(), None) is None  # type: ignore[arg-type]
    from types import SimpleNamespace

    row = SimpleNamespace(display_name="Alice", email="a@x")
    sess = _QueueSession(get_q=[row])
    assert await MeetingService._name_for(sess, uuid4()) == "Alice"  # type: ignore[arg-type]
    row2 = SimpleNamespace(display_name=None, email="b@x")
    sess2 = _QueueSession(get_q=[row2])
    assert await MeetingService._name_for(sess2, uuid4()) == "b@x"  # type: ignore[arg-type]
    assert await MeetingService._name_for(_QueueSession(), uuid4()) is None  # type: ignore[arg-type]


async def test_gremium_name_for_none_and_value() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._gremium_name_for(None) is None
    from types import SimpleNamespace

    svc2 = MeetingService(_QueueSession(scalar_q=[SimpleNamespace(name="StuPa")]))  # type: ignore[arg-type]
    assert await svc2._gremium_name_for(uuid4()) == "StuPa"
    svc3 = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc3._gremium_name_for(uuid4()) is None


async def test_emit_without_principal() -> None:
    m = _meeting()
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    out = await svc._emit(m, None)
    assert out.can_manage is False
    assert out.gremium_id == m.gremium_id


def _vote_row(
    *,
    meeting_id: UUID | None,
    status: str = "open",
    secret: bool = True,
    result: str | None = None,
    eligible: int = 0,
) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        id=uuid4(),
        meeting_id=meeting_id,
        application_id=uuid4(),
        agenda_item_id=uuid4(),
        question="Q?",
        eligible_group=str(uuid4()),
        config={"options": ["yes", "no"], "majorityRule": "simple", "secret": secret},
        status=status,
        result=result,
        eligible_count=eligible,
        opens_at=None,
        closed_at=None,
        created_at=datetime(2026, 6, 8, tzinfo=UTC),
    )


async def test_votes_for_empty() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._votes_for([]) == {}


async def test_present_seats_of_no_meeting_reads_nothing() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._present_seats([]) == {}


async def test_vote_tallies_empty() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._vote_tallies([], {}) == {}


async def test_votes_for_closed_revealed(presence: Presence) -> None:
    """Reveal a closed vote.

    The execute order: `_votes_for` selects the votes with `scalars().all()`.
    `_vote_tallies` then reads the secret ballots with one `execute().all()`.
    The fake session returns, in order: the votes and the secret ballots. The fixture
    `presence` gives the present count (spec 000946).
    """
    mid = uuid4()
    vrow = _vote_row(meeting_id=mid, status="closed", result="passed", eligible=2)
    presence.here = Present(members=2)
    sess = _QueueSession(
        executes=[
            res(vrow),
            res((vrow.id, "yes"), (vrow.id, "no")),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._votes_for([mid])
    assert mid in out
    item = out[mid][0]
    assert item.revealed is True
    assert item.counts == {"yes": 1, "no": 1}
    assert item.voted == 2
    assert item.present == 2


def _persons_by_vote(count: int) -> Any:
    """Stand-in for `_voters_by_vote`: `count` persons cast in each running vote."""

    async def _voters(_self: Any, vote_ids: list[Any]) -> dict[Any, int]:
        return dict.fromkeys(vote_ids, count)

    return _voters


async def test_voters_by_vote_counts_per_vote() -> None:
    """(spec 000933): one batched read, and none without a running vote."""
    vote_id = uuid4()
    svc = MeetingService(_QueueSession(executes=[res((vote_id, 2))]))  # type: ignore[arg-type]
    assert await svc._voters_by_vote([]) == {}
    assert await svc._voters_by_vote([vote_id]) == {vote_id: 2}


async def test_votes_for_open_hidden(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide the tally of an open vote.

    The fake session returns, in order: the votes, the secret ballots and the present
    count.
    """
    mid = uuid4()
    vrow = _vote_row(meeting_id=mid, status="open", eligible=3)
    sess = _QueueSession(
        executes=[
            res(vrow),
            res((vrow.id, "yes")),
        ]
    )
    monkeypatch.setattr(MeetingService, "_voters_by_vote", _persons_by_vote(1))
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._votes_for([mid])
    item = out[mid][0]
    assert item.revealed is False
    assert item.counts == {}
    assert item.leading is None
    assert item.voted == 1


async def test_votes_for_open_all_voted_stays_hidden(
    monkeypatch: pytest.MonkeyPatch, presence: Presence
) -> None:
    """Keep the tally of an open vote hidden even when every present member voted.

    The fake session returns, in order: the votes, two secret ballots and two present
    members.
    """
    mid = uuid4()
    vrow = _vote_row(meeting_id=mid, status="open", eligible=2)
    presence.here = Present(members=2)
    sess = _QueueSession(
        executes=[
            res(vrow),
            res((vrow.id, "yes"), (vrow.id, "yes")),
        ]
    )
    monkeypatch.setattr(MeetingService, "_voters_by_vote", _persons_by_vote(2))
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._votes_for([mid])
    item = out[mid][0]
    assert item.revealed is False
    assert item.counts == {}
    assert item.leading is None
    assert item.voted == 2
    assert item.present == 2


async def test_votes_for_skips_unbound_vote() -> None:
    """Skip a vote without a meeting.

    The vote with `meeting_id` None hits the `continue` branch of `_votes_for`. The call
    passes the id on to the read of the present count, but the loop skips the vote.
    """
    vrow = _vote_row(meeting_id=None)
    sess = _QueueSession(
        executes=[
            res(vrow),
            res(),
            res(),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._votes_for([uuid4()])
    assert out == {}


async def test_votes_for_config_not_dict() -> None:
    """Read a config that is no dict.

    A `VoteConfig` instance takes the `else {}` branch of the guest check in `_votes_for`,
    so the vote counts as a members vote. `_vote_tallies` still validates the config, because
    `VoteConfig.from_stored` accepts an instance as it is. Without a principal (a broadcast)
    the vote carries no own ballot.
    """
    from app.shared.config_schemas import VoteConfig

    mid = uuid4()
    vrow = _vote_row(meeting_id=mid, status="closed", result="passed")
    vrow.config = VoteConfig.model_validate({"options": ["yes", "no"], "majorityRule": "simple"})
    sess = _QueueSession(
        executes=[
            res(vrow),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._votes_for([mid])
    item = out[mid][0]
    assert item.options == ["yes", "no"]
    assert item.majority_rule == "simple"
    assert item.my_ballot is None


async def test_vote_tallies_failed_reason_set() -> None:
    """Compute `failed_reason` for a closed vote with a result."""
    mid = uuid4()
    vrow = _vote_row(meeting_id=mid, status="closed", result="rejected", eligible=10)
    sess = _QueueSession(executes=[res((vrow.id, "no"), (vrow.id, "no"))])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._vote_tallies([vrow], {})
    counts, _leading, reason = out[vrow.id]
    assert counts == {"yes": 0, "no": 2}
    assert reason in ("quorum", "majority")


async def test_list_admin_no_filter() -> None:
    """List the meetings of an admin without a filter.

    The fake session returns, in order: the meetings, no protocol rows, the gremium names
    and no votes.
    """
    m = _meeting()
    sess = _QueueSession(
        executes=[
            res(m),
            res(),
            res((m.gremium_id, "StuPa")),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.list(_admin())
    assert [o.id for o in out] == [m.id]
    assert out[0].gremium_name == "StuPa"


async def test_list_with_gremium_filter_and_visibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List with a gremium filter and the visibility of a non-admin.

    The fake session returns, in order: the pool gremium (in `_visible`), no delegated
    meetings, the meetings, no protocol rows, the gremium names, the principal id, no
    `vote.cast` and no votes.
    """
    m = _meeting()

    async def _members(_s, _sub, now=None):
        return {m.gremium_id}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    sess = _QueueSession(
        executes=[
            res(m.gremium_id),
            res(),
            res(m),
            res(),
            res((m.gremium_id, "G")),
            res(uuid4()),
            res(),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.list(_principal(), m.gremium_id)
    assert [o.id for o in out] == [m.id]


async def test_list_with_date_range() -> None:
    """List with a date range.

    The fake session returns, in order: the meetings, no protocol rows, the gremium names
    and no votes.
    """
    m = _meeting()
    sess = _QueueSession(
        executes=[
            res(m),
            res(),
            res((m.gremium_id, "StuPa")),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.list(_admin(), date_from=date(2026, 9, 28), date_to=date(2026, 11, 8))
    assert [o.id for o in out] == [m.id]


async def test_decorate_empty() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._decorate([], _admin()) == []


async def test_decorate_non_admin_protokollant_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Set the write flag of a non-admin protokollant.

    The four permission queries run through the mocked `gremium_ids_with_permission` and
    consume no execute result. The fake session returns, in order: no protocol rows, the
    gremium names, the protokollant names, the principal id that matches the protokollant,
    and no votes. The write flag then comes from the protokollant. The test also keeps
    `SimpleNamespace` in use.
    """
    m = _meeting()
    my = uuid4()
    m.protokollant_id = my
    from types import SimpleNamespace

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    sess = _QueueSession(
        executes=[
            res(),
            res((m.gremium_id, "G")),
            res((my, "Bob", "bob@x")),
            res(my),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc._decorate([m], _principal())
    assert out[0].protokollant_name == "Bob"
    assert out[0].can_write is True
    assert out[0].can_manage_votes is True
    _ = SimpleNamespace


async def test_list_filter_gremien_admin_sorted() -> None:
    g1, g2 = uuid4(), uuid4()
    sess = _QueueSession(executes=[res((g1, "Zeta", None), (g2, "alpha", None))])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.list_filter_gremien(_admin())
    assert [g.name for g in out] == ["alpha", "Zeta"]


async def test_list_filter_gremien_non_admin_visibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List the filter gremien of a non-admin.

    The fake session returns, in order: no pool gremien, no delegated meetings and the
    gremium rows.
    """
    g1 = uuid4()

    async def _members(_s, _sub, now=None):
        return {g1}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    sess = _QueueSession(
        executes=[
            res(),
            res(),
            res((g1, "Beta", None)),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.list_filter_gremien(_principal())
    assert [g.name for g in out] == ["Beta"]


async def test_list_timeline_upcoming_pagination() -> None:
    """Page the upcoming timeline.

    A limit of 1 loads 2 rows, so `has_more` turns True and the page returns 1 row. The fake
    session returns, in order: the timeline rows, no protocol rows, the gremium names and no
    votes.
    """
    m1, m2 = _meeting(status="live"), _meeting(status="planned")
    ts1 = datetime(2026, 6, 16, 9, 0)
    ts2 = datetime(2026, 6, 17, 9, 0)
    sess = _QueueSession(
        executes=[
            res((m1, ts1), (m2, ts2)),
            res(),
            res((m1.gremium_id, "G")),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(_admin(), direction="upcoming", limit=1)
    assert len(page.items) == 1
    assert page.next_cursor is not None


async def test_list_timeline_past_with_cursor_and_gremium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Page the past timeline with a cursor and a gremium.

    The fake session returns, in order: the pool gremium (in `_visible`), no delegated
    meetings, one row (within the limit, so no next page), no protocol rows, the names, the
    principal id, no `vote.cast` and no votes.
    """
    m = _meeting(status="closed")
    ts = datetime(2026, 6, 10, 9, 0)
    cursor = _encode_cursor(datetime(2026, 6, 16, 9, 0), uuid4())

    async def _members(_s, _sub, now=None):
        return {m.gremium_id}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    sess = _QueueSession(
        executes=[
            res(m.gremium_id),
            res(),
            res((m, ts)),
            res(),
            res((m.gremium_id, "G")),
            res(uuid4()),
            res(),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(
        _principal(),
        direction="past",
        cursor=cursor,
        limit=20,
        gremium_id=m.gremium_id,
    )
    assert [i.id for i in page.items] == [m.id]
    assert page.next_cursor is None


async def test_list_timeline_empty_rows_no_cursor() -> None:
    """Return no cursor for an empty timeline."""
    sess = _QueueSession(executes=[res()])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(_admin(), direction="upcoming")
    assert page.items == []
    assert page.next_cursor is None


async def test_list_timeline_past_without_cursor() -> None:
    """Page the past timeline without a cursor.

    The fake session returns, in order: the rows, no protocol rows, the names and no votes.
    """
    m = _meeting(status="closed")
    ts = datetime(2026, 6, 10, 9, 0)
    sess = _QueueSession(
        executes=[
            res((m, ts)),
            res(),
            res((m.gremium_id, "G")),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(_admin(), direction="past")
    assert [i.id for i in page.items] == [m.id]


async def test_list_timeline_search_branch() -> None:
    """Search the timeline.

    The fake session returns, in order: the search rows (`scalars().all()`), no protocol
    rows, the names and no votes.
    """
    m = _meeting()
    sess = _QueueSession(
        executes=[
            res(m),
            res(),
            res((m.gremium_id, "G")),
            res(),
        ],
        bind=True,
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(_admin(), direction="upcoming", q="  GV  ")
    assert [i.id for i in page.items] == [m.id]


async def test_search_timeline_pagination_and_gremium(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Page the search with a gremium.

    The fake session returns, in order: the pool gremium, no delegated meetings, the search
    rows (one past the limit, so `has_more`), no protocol rows, the names, the empty
    permission queries, the principal id, no `vote.cast` and no votes.
    """
    m1, m2 = _meeting(), _meeting(gremium_id=None)
    m2.gremium_id = m1.gremium_id

    async def _members(_s, _sub, now=None):
        return {m1.gremium_id}

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _members)
    sess = _QueueSession(
        executes=[
            res(m1.gremium_id),
            res(),
            res(m1, m2),
            res(),
            res((m1.gremium_id, "G")),
            res(uuid4()),
            res(),
            res(),
        ],
        bind=True,
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(
        _principal(), direction="upcoming", q="GV", limit=1, gremium_id=m1.gremium_id
    )
    assert len(page.items) == 1
    assert page.next_cursor is not None


async def test_create_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    from app.modules.livevote.schemas import MeetingCreate

    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.create(
            MeetingCreate(
                gremiumId=uuid4(), title="GV", date=date(2026, 6, 20), startTime=time(18, 0)
            ),
            _principal(),
        )


async def test_create_ok_no_protokollant() -> None:
    from app.modules.livevote.schemas import MeetingCreate

    sess = _QueueSession()
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.create(
        MeetingCreate(gremiumId=uuid4(), title="GV", date=date(2026, 6, 20), startTime=time(18, 0)),
        _admin(),
    )
    assert out.status == "planned"
    assert sess.committed == 1


async def test_resolve_protokollant_none() -> None:
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc._resolve_protokollant(uuid4(), None) is None


async def test_resolve_protokollant_not_found() -> None:
    svc = MeetingService(_QueueSession(get_q=[None]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc._resolve_protokollant(uuid4(), uuid4())


async def test_resolve_protokollant_not_member(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(handover_mod, "gremium_member_ids", _none)
    svc = MeetingService(_QueueSession(get_q=[SimpleNamespace(sub="x")]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc._resolve_protokollant(uuid4(), uuid4())


async def test_resolve_protokollant_needs_protocol_write(monkeypatch: pytest.MonkeyPatch) -> None:
    """A member without `protocol.write` cannot keep the minutes (422)."""
    from types import SimpleNamespace

    gid = uuid4()

    async def _member(_s, _sub, now=None):
        return {gid}

    async def _no_keepers(_s, _gid, now=None):
        return set()

    monkeypatch.setattr(handover_mod, "gremium_member_ids", _member)
    monkeypatch.setattr(handover_mod, "keeper_principal_ids", _no_keepers)
    svc = MeetingService(_QueueSession(get_q=[SimpleNamespace(sub="x")]))  # type: ignore[arg-type]
    with pytest.raises(ValidationProblem) as ei:
        await svc._resolve_protokollant(gid, uuid4())
    assert ei.value.code == "protokollant_needs_protocol_write"


async def test_resolve_protokollant_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    gid = uuid4()

    async def _member(_s, _sub, now=None):
        return {gid}

    pid = uuid4()

    async def _keepers(_s, _gid, now=None):
        return {pid}

    monkeypatch.setattr(handover_mod, "gremium_member_ids", _member)
    monkeypatch.setattr(handover_mod, "keeper_principal_ids", _keepers)
    svc = MeetingService(_QueueSession(get_q=[SimpleNamespace(sub="x")]))  # type: ignore[arg-type]
    assert await svc._resolve_protokollant(gid, pid) == pid


async def test_patch_wants_manage_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.patch(m.id, MeetingPatch(date=date(2026, 7, 1)), _principal())


async def test_patch_wants_write_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refuse a write patch without the write access.

    The order is `_get`, then `can_write`. `can_manage` finds no permission,
    `_is_protokollant` runs no query because `protokollant_id` is None, and the
    `protocol.write` permission is absent too.
    """
    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    async def _nomember(_s, _sub, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _nomember)
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.patch(m.id, MeetingPatch(status="closed"), _principal())


async def test_patch_closed_reopen_conflict() -> None:
    m = _meeting(status="closed")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(m.id, MeetingPatch(status="live"), _admin())


@pytest.mark.parametrize("state", ["rendering", "final"])
async def test_patch_closed_settings_frozen(state: str) -> None:
    """(spec 000982): a final protocol closes the head data."""
    m = _meeting(status="closed")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)], scalar_q=[state]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError) as ei:
        await svc.patch(m.id, MeetingPatch(date=date(2026, 7, 1)), _admin())
    assert ei.value.code == "protocol_final"


async def test_patch_closed_keeps_its_kind() -> None:
    """(spec 000982): the kind closes with the meeting."""
    m = _meeting(status="closed")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError) as ei:
        await svc.patch(m.id, MeetingPatch(kind="extraordinary"), _admin())
    assert ei.value.code == "meeting_closed"


async def test_patch_end_before_start_bad_request() -> None:
    m = _meeting()
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(BadRequestError):
        await svc.patch(
            m.id,
            MeetingPatch(startTime=time(18, 0), endTime=time(17, 0)),
            _admin(),
        )


async def test_patch_protokollant_finalized_conflict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    m = _meeting()

    async def _final(self, _mid):
        return True

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(m.id, MeetingPatch(protokollantId=uuid4()), _admin())


async def test_patch_protokollant_resolved(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve a new protokollant on a patch.

    The order is `_get`, then the get of `_resolve_protokollant` gives the row, then `_emit`
    reads the name, the gremium and the flags over the admin shortcut. `_votes_for` stays
    empty.
    """
    from types import SimpleNamespace

    m = _meeting()
    new_pid = uuid4()

    async def _final(self, _mid):
        return False

    async def _member(_s, _sub, now=None):
        return {m.gremium_id}

    async def _keepers(_s, _gid, now=None):
        return {new_pid}

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    monkeypatch.setattr(handover_mod, "gremium_member_ids", _member)
    monkeypatch.setattr(handover_mod, "keeper_principal_ids", _keepers)
    from app.modules.livevote.schemas import MeetingPatch

    sess = _QueueSession(
        executes=[res(m)],
        get_q=[SimpleNamespace(sub="x")],
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(protokollantId=new_pid), _admin())
    assert m.protokollant_id == new_pid
    assert out.protokollant_id == new_pid


async def test_patch_going_live_without_protokollant_conflict() -> None:
    m = _meeting()
    m.protokollant_id = None
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(m.id, MeetingPatch(status="live"), _admin())


async def test_patch_going_live_ok_with_publisher() -> None:
    """Start a meeting with a publisher.

    The order is `_get`, then `_emit`, where the name get and the gremium get both give
    None. `_votes_for` stays empty.
    """
    m = _meeting()
    m.protokollant_id = uuid4()
    from app.modules.livevote.schemas import MeetingPatch

    class _Pub:
        def __init__(self) -> None:
            self.states: list[Any] = []

        async def meeting_state(self, out: Any) -> None:
            self.states.append(out)

    pub = _Pub()
    sess = _QueueSession(executes=[res(m)])
    svc = MeetingService(sess, pub)  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(status="live", activeApplicationId=uuid4()), _admin())
    assert out.status == "live"
    assert len(pub.states) == 1


async def test_patch_close_waits_for_a_pending_lot() -> None:
    """Refuse the close while an election waits for the lot (spec 000027).

    After `_get` the open-vote check finds nothing and the lot check finds an election.
    """
    m = _meeting(status="live")
    from app.modules.livevote.schemas import MeetingPatch

    session = _QueueSession(executes=[res(m), res(), res(m.id)])
    svc = MeetingService(session)  # type: ignore[arg-type]
    with pytest.raises(ConflictError) as refused:
        await svc.patch(m.id, MeetingPatch(status="closed"), _admin())
    assert refused.value.code == "lot_pending"
    assert m.status == "live" and session.committed == 0


async def test_patch_close_stamps_closed_at() -> None:
    """Stamp `closed_at` on the close.

    After `_get` the open-vote check and the draft cancel find nothing.
    """
    m = _meeting(status="live")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(status="closed"), _admin())
    assert out.status == "closed"
    assert m.closed_at is not None


async def test_patch_set_times_and_end() -> None:
    m = _meeting()
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(startTime=time(18, 0), endTime=time(20, 0)), _admin())
    assert m.start_time == time(18, 0)
    assert m.end_time == time(20, 0)
    assert out.start_time == time(18, 0)


async def test_patch_set_date() -> None:
    """Patch the date of a planned meeting."""
    m = _meeting()
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(date=date(2026, 7, 1)), _admin())
    assert m.date == date(2026, 7, 1)
    assert out.date == date(2026, 7, 1)


def _keeper(monkeypatch: pytest.MonkeyPatch, *, scope: set[str] | None = None) -> Principal:
    """Act as the protokollant of every meeting: the sub `keeper`."""

    async def _is_keeper(_self: Any, _meeting: Any, principal: Principal) -> bool:
        return principal.sub == "keeper"

    monkeypatch.setattr(MeetingService, "_is_protokollant", _is_keeper)
    capped = None if scope is None else frozenset(scope)
    return Principal(sub="keeper", permissions=set(), roles=[], scope_permissions=capped)


@pytest.mark.parametrize("who", ["role", "admin", "scoped keeper"])
async def test_patch_current_item_forbidden_without_the_minutes(
    who: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuse the move of the current item to everybody but the protokollant.

    Not a gremium role, not the session lead or the admin, and not a token of the
    protokollant without `protocol.write` moves the room.
    """
    m = _meeting(status="live")

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    from app.modules.livevote.schemas import MeetingPatch

    principal = {
        "role": _principal(),
        "admin": _admin(),
        "scoped keeper": _keeper(monkeypatch, scope={"vote.manage"}),
    }[who]
    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.patch(m.id, MeetingPatch(currentAgendaItemId=uuid4()), principal)


async def test_patch_current_item_closed_conflict(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting(status="closed")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(m.id, MeetingPatch(currentAgendaItemId=uuid4()), _keeper(monkeypatch))


async def test_patch_current_item_of_other_meeting_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Answer 404 for a current item of another meeting.

    The item lookup answers with a foreign meeting id.
    """
    m = _meeting(status="live")
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)], scalar_q=[uuid4()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.patch(m.id, MeetingPatch(currentAgendaItemId=uuid4()), _keeper(monkeypatch))


async def test_patch_current_item_set_and_broadcast(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting(status="live")
    from app.modules.livevote.schemas import MeetingPatch

    class _Pub:
        def __init__(self) -> None:
            self.states: list[Any] = []

        async def meeting_state(self, out: Any) -> None:
            self.states.append(out)

    pub = _Pub()
    tid = uuid4()
    svc = MeetingService(_QueueSession(executes=[res(m)], scalar_q=[m.id]), pub)  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(currentAgendaItemId=tid), _keeper(monkeypatch))
    assert m.current_agenda_item_id == tid
    assert out.current_agenda_item_id == tid
    assert pub.states[0].current_agenda_item_id == tid


async def test_patch_current_item_clear(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear the current item.

    `null` clears the item and skips the ownership lookup.
    """
    m = _meeting(status="live")
    m.current_agenda_item_id = uuid4()
    from app.modules.livevote.schemas import MeetingPatch

    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    out = await svc.patch(m.id, MeetingPatch(currentAgendaItemId=None), _keeper(monkeypatch))
    assert m.current_agenda_item_id is None
    assert out.current_agenda_item_id is None


async def test_broadcast_state_with_publisher() -> None:
    m = _meeting()

    class _Pub:
        def __init__(self) -> None:
            self.n = 0

        async def meeting_state(self, _out: Any) -> None:
            self.n += 1

    pub = _Pub()
    sess = _QueueSession(executes=[res(m)])
    svc = MeetingService(sess, pub)  # type: ignore[arg-type]
    await svc.broadcast_state(m.id, _admin())
    assert pub.n == 1


async def test_broadcast_state_no_publisher() -> None:
    """Broadcast nothing and raise no error without a publisher."""
    m = _meeting()
    sess = _QueueSession(executes=[res(m)])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    await svc.broadcast_state(m.id, _admin())


async def test_broadcast_agenda_with_and_without_publisher() -> None:
    """Publish `agenda_changed` for one item, and nothing without a publisher."""
    broker = InMemoryBroker()
    meeting_id, item_id = uuid4(), uuid4()
    async with broker.subscribe(meeting_channel(meeting_id)) as sub:
        await MeetingService(_QueueSession(), BrokerPublisher(broker)).broadcast_agenda(  # type: ignore[arg-type]
            meeting_id, item_id
        )
        await MeetingService(_QueueSession()).broadcast_agenda(meeting_id, item_id)  # type: ignore[arg-type]
        message = await anext(aiter(sub))
    assert message == {"type": "agenda_changed", "agendaItemId": str(item_id)}


async def test_protocol_final_true_false() -> None:
    svc = MeetingService(_QueueSession(scalar_q=["final"]))  # type: ignore[arg-type]
    assert await svc._protocol_final(uuid4()) is True
    svc2 = MeetingService(_QueueSession(scalar_q=["draft"]))  # type: ignore[arg-type]
    assert await svc2._protocol_final(uuid4()) is False


async def test_open_vote_returns_row() -> None:
    from app.modules.voting.models import Vote

    vote = Vote(application_id=uuid4(), eligible_group="g", config={})
    svc = MeetingService(_QueueSession(executes=[res(vote)]))  # type: ignore[arg-type]
    assert await svc.open_vote(uuid4()) is vote


async def test_agenda_item_has_vote() -> None:
    svc = MeetingService(_QueueSession(executes=[res(uuid4())]))  # type: ignore[arg-type]
    assert await svc.agenda_item_has_vote(uuid4()) is True
    svc2 = MeetingService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    assert await svc2.agenda_item_has_vote(uuid4()) is False


async def test_agenda_item_has_vote_excludes_cancelled() -> None:
    """Leave the cancelled votes out of the vote guard.

    The guard statement must filter on `status != 'cancelled'`, because without that filter
    one cancelled application vote blocks the reopen forever.
    """
    sess = _QueueSession(executes=[res()])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    await svc.agenda_item_has_vote(uuid4())
    rendered = str(sess.last_statement.compile(compile_kwargs={"literal_binds": True}))
    assert "status" in rendered and "cancelled" in rendered


async def test_application_state_kind() -> None:
    svc = MeetingService(_QueueSession(scalar_q=["vote"]))  # type: ignore[arg-type]
    assert await svc.application_state_kind(uuid4()) == "vote"


async def test_gremium_quorum_percent() -> None:
    svc = MeetingService(_QueueSession(executes=[res(50)]))  # type: ignore[arg-type]
    assert await svc.gremium_quorum_percent(uuid4()) == 50


async def test_gremium_repeat_quorum_percent() -> None:
    """Read the repeat quorum of a Gremium (spec 000902)."""
    svc = MeetingService(_QueueSession(executes=[res(25)]))  # type: ignore[arg-type]
    assert await svc.gremium_repeat_quorum_percent(uuid4()) == 25


async def test_vote_eligible_count() -> None:
    """Count the vote-eligible members.

    A member with two roles that hold `vote.cast` counts once (spec 003563).
    """
    p1, p2 = uuid4(), uuid4()
    rows = res(p1, p2, p1)
    svc = MeetingService(_QueueSession(executes=[rows]))  # type: ignore[arg-type]
    assert await svc.vote_eligible_count(uuid4()) == 2


async def test_assert_can_read_delegation_branch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow the read through a delegation.

    `_get` gives the meeting. The pool is empty, so no gremium is visible.
    `_delegated_meeting_ids` gives the meeting id, which allows the read.
    """
    m = _meeting()

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _none)
    sess = _QueueSession(executes=[res(m), res(), res(m.id)])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    await svc.assert_can_read(m.id, _principal())


def test_title_of_variants() -> None:
    assert title_of(None) is None
    assert title_of({}) is None
    assert title_of({"title": "  Hi  "}) == "Hi"
    assert title_of({"title": "   "}) is None
    assert title_of({"title": 5}) is None


def _agenda_item(
    *,
    application_id: UUID | None = None,
    title: str | None = None,
    position: int = 0,
    non_public: bool = False,
    body: str | None = None,
) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        id=uuid4(),
        meeting_id=uuid4(),
        application_id=application_id,
        todo_id=None,
        title=title,
        body=body,
        position=position,
        non_public=non_public,
        done_at=None,
        started_at=None,
        estimated_minutes=None,
    )


def _app_row(
    *, state_id: UUID | None, title: str | None = "App", vote_gremium_id: UUID | None = None
) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        id=uuid4(),
        current_state_id=state_id,
        vote_gremium_id=vote_gremium_id,
        data={"title": title} if title else {},
        amount=None,
        created_at=datetime(2026, 6, 8, tzinfo=UTC),
    )


def _state_row(*, gremium_id: UUID, kind: str = "vote") -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        id=uuid4(),
        kind=kind,
        config={"gremiumId": str(gremium_id)},
        label_i18n={"de": "Beschluss"},
    )


async def test_agenda_meeting_not_found() -> None:
    svc = AgendaService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc._meeting(uuid4())


async def test_agenda_item_not_found() -> None:
    svc = AgendaService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.item(uuid4(), uuid4())


async def test_agenda_item_found() -> None:
    item = _agenda_item()
    svc = AgendaService(_QueueSession(executes=[res(item)]))  # type: ignore[arg-type]
    assert await svc.item(uuid4(), item.id) is item


async def test_state_labels() -> None:
    sid = uuid4()
    svc = AgendaService(_QueueSession(executes=[_Result([(sid, {"de": "B"})])]))  # type: ignore[arg-type]
    assert await svc._state_labels({sid}) == {sid: {"de": "B"}}
    assert await AgendaService(_QueueSession())._state_labels(set()) == {}  # type: ignore[arg-type]


async def test_agenda_list_empty() -> None:
    m = _meeting()
    sess = _QueueSession(executes=[res(m)], scalars_q=[[]])
    svc = AgendaService(sess)  # type: ignore[arg-type]
    assert await svc.list(m.id) == []


async def test_agenda_list_with_application_and_freetext() -> None:
    """List an application item and a free-text item.

    The fake session returns, in order: the meeting, the agenda items, the applications and
    the states.
    """
    m = _meeting()
    gid = m.gremium_id
    state = _state_row(gremium_id=gid)
    app = _app_row(state_id=state.id, title="Mein Antrag")
    item_app = _agenda_item(application_id=app.id, position=0)
    item_free = _agenda_item(title="Freitext-TOP", position=1, body="Notiz")
    sess = _QueueSession(
        executes=[res(m)],
        scalars_q=[
            [item_app, item_free],
            [app],
            [state],
        ],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    out = await svc.list(m.id)
    assert out[0].title == "Mein Antrag"
    assert out[0].state_label == {"de": "Beschluss"}
    assert out[1].title == "Freitext-TOP"
    assert out[1].state_label is None


async def test_agenda_list_app_without_state() -> None:
    """List an application without a state.

    The session returns the items and the applications. No state ids remain, so the states
    stay empty without a scalars call.
    """
    m = _meeting()
    app = _app_row(state_id=None, title="Antrag")
    item = _agenda_item(application_id=app.id)
    sess = _QueueSession(
        executes=[res(m)],
        scalars_q=[
            [item],
            [app],
        ],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    out = await svc.list(m.id)
    assert out[0].state_label is None
    assert out[0].title == "Antrag"


async def test_agenda_list_app_missing() -> None:
    """List an item whose application is missing.

    The item references an application id, but no application comes back, so the title falls
    back to the title of the row.
    """
    m = _meeting()
    item = _agenda_item(application_id=uuid4())
    sess = _QueueSession(
        executes=[res(m)],
        scalars_q=[
            [item],
            [],
        ],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    out = await svc.list(m.id)
    assert out[0].title is None


async def test_set_body_meeting_not_found() -> None:
    svc = AgendaService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.set_body(uuid4(), uuid4(), body="x")


async def test_set_body_item_not_found() -> None:
    m = _meeting(status="live")
    svc = AgendaService(_QueueSession(executes=[res(m), res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.set_body(m.id, uuid4(), body="x")


async def test_set_body_updates_all_fields(audit_calls: list[dict[str, Any]]) -> None:
    """Update the body, the title and the flag of an item.

    The session answers `_meeting`, the item lookup and the `_meeting` of `list()`, then no
    agenda items. The live minutes are not audited, the rename and the flag are.
    """
    m = _meeting(status="live")
    item = _agenda_item(application_id=None, title="old")
    sess = _QueueSession(
        executes=[res(m), res(item), res(m)],
        scalars_q=[[]],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.set_body(m.id, item.id, body="**md**", title=" new ", non_public=True, actor="mgr")
    assert item.body == "**md**"
    assert item.title == "new"
    assert item.non_public is True
    assert sess.committed == 1
    [entry] = audit_calls
    assert entry["action"].value == "agenda_item_update"
    assert entry["actor"] == "mgr"
    assert entry["data"]["fields"] == ["title", "nonPublic"]
    assert entry["target_id"] == str(item.meeting_id)


async def test_set_body_without_change_writes_no_audit(
    audit_calls: list[dict[str, Any]],
) -> None:
    m = _meeting(status="live")
    item = _agenda_item(application_id=None, title="same", body="text")
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_body(  # type: ignore[arg-type]
        m.id, item.id, body="text", title="same", non_public=False, actor="mgr"
    )
    assert audit_calls == []
    assert sess.committed == 1


async def test_set_body_renames_application_top() -> None:
    """An application item takes its own title, which replaces the application title."""
    m = _meeting()
    item = _agenda_item(application_id=uuid4(), title=None)
    app = SimpleNamespace(data={"title": "Antrag"})
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]], get_q=[app])
    await AgendaService(sess).set_body(m.id, item.id, title=" Eigener Titel ")  # type: ignore[arg-type]
    assert item.title == "Eigener Titel"


async def test_set_body_application_title_clears_own_title() -> None:
    """A rename to the application title removes the own title of an application item."""
    m = _meeting()
    item = _agenda_item(application_id=uuid4(), title="Eigener Titel")
    app = SimpleNamespace(data={"title": "Antrag"})
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]], get_q=[app])
    await AgendaService(sess).set_body(m.id, item.id, title="Antrag")  # type: ignore[arg-type]
    assert item.title is None


async def test_set_body_on_planned_meeting_ok(audit_calls: list[dict[str, Any]]) -> None:
    """The minutes of an item can be written before the meeting starts.

    The preparation is not a correction of the minutes, so it writes no audit entry.
    """
    m = _meeting(status="planned")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_body(m.id, item.id, body="x")  # type: ignore[arg-type]
    assert item.body == "x"
    assert sess.committed == 1
    assert audit_calls == []


async def test_set_non_public_on_planned_meeting_ok() -> None:
    """Marking an item non-public is planning work and passes before the start."""
    m = _meeting(status="planned")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_body(m.id, item.id, non_public=True)  # type: ignore[arg-type]
    assert item.non_public is True


async def test_set_body_after_close_with_draft_protocol_is_audited(
    audit_calls: list[dict[str, Any]],
) -> None:
    """The minutes stay open after the close while the protocol is a draft.

    A correction after the close goes into the audit log, without the text.
    """
    m = _meeting(status="closed")
    item = _agenda_item(body="old")
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]], scalar_q=["draft"])
    await AgendaService(sess).set_body(m.id, item.id, body="fixed", actor="mgr")  # type: ignore[arg-type]
    assert item.body == "fixed"
    [entry] = audit_calls
    assert entry["data"]["fields"] == ["body"]
    assert "fixed" not in str(entry["data"])


@pytest.mark.parametrize("protocol_status", ["rendering", "final", None])
@pytest.mark.parametrize("field", ["body", "non_public"])
async def test_set_body_after_close_with_locked_protocol_conflicts(
    protocol_status: str | None, field: str
) -> None:
    m = _meeting(status="closed")
    item = _agenda_item(body="old")
    sess = _QueueSession(executes=[res(m), res(item)], scalar_q=[protocol_status])
    kwargs: dict[str, Any] = {"body": "x"} if field == "body" else {"non_public": True}
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).set_body(m.id, item.id, **kwargs)  # type: ignore[arg-type]
    assert ei.value.code == "protocol_final"
    assert item.body == "old"


async def test_rename_after_close_follows_the_protocol() -> None:
    """(spec 000982): a rename is open until the protocol is final."""
    m = _meeting(status="closed")
    item = _agenda_item(application_id=None, title="old")
    sess = _QueueSession(executes=[res(m), res(item)], scalar_q=["final"])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).set_body(m.id, item.id, title="new")  # type: ignore[arg-type]
    assert ei.value.code == "protocol_final"
    assert item.title == "old"


async def test_reorder(audit_calls: list[dict[str, Any]]) -> None:
    """Reorder the agenda items.

    The session answers `_meeting` twice, the rows to reorder and no items for `list()`. The
    new order is b, then a, then an unknown id for the None branch.
    """
    m = _meeting()
    a = _agenda_item(position=5)
    b = _agenda_item(position=9)
    sess = _QueueSession(
        executes=[res(m), res(m)],
        scalars_q=[
            [a, b],
            [],
        ],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.reorder(m.id, [b.id, a.id, uuid4()], actor="mgr")
    assert b.position == 0
    assert a.position == 1
    [entry] = audit_calls
    assert entry["action"].value == "agenda_reorder"
    assert entry["data"] == {"itemIds": [str(b.id), str(a.id)]}


async def test_reorder_after_close_conflicts() -> None:
    m = _meeting(status="closed")
    sess = _QueueSession(executes=[res(m)])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).reorder(m.id, [uuid4()])  # type: ignore[arg-type]
    assert ei.value.code == "meeting_closed"
    assert sess.committed == 0


async def test_assignable_no_vote_states() -> None:
    """Return no candidates without vote states; nothing is on the agenda."""
    m = _meeting()
    sess = _QueueSession(executes=[res(m)], scalars_q=[[], []])
    svc = AgendaService(sess)  # type: ignore[arg-type]
    assert await svc.assignable(m.id) == []


async def test_assignable_filters_existing_and_maps() -> None:
    """The candidates come from `vote_gremium_id` (the snapshot), not from the states.

    The session answers `_meeting` and the labels, the application ids on the agenda and the
    applications that the Gremium decides. An application on the agenda drops out.
    """
    m = _meeting()
    gid = m.gremium_id
    state = _state_row(gremium_id=gid)
    app_in = _app_row(state_id=state.id, title="Neu", vote_gremium_id=gid)
    app_existing = _app_row(state_id=state.id, title="Schon dran", vote_gremium_id=gid)
    app_nostate = _app_row(state_id=None, title="Keiner", vote_gremium_id=gid)
    sess = _QueueSession(
        executes=[res(m), _Result([(state.id, state.label_i18n)])],
        scalars_q=[
            [app_existing.id],
            [app_in, app_existing, app_nostate],
        ],
    )
    out = await AgendaService(sess).assignable(m.id)  # type: ignore[arg-type]
    by_title = {o.title: o for o in out}
    assert by_title["Neu"].state_label == state.label_i18n
    assert "Schon dran" not in by_title
    assert by_title["Keiner"].state_label is None


async def test_next_position_empty_and_existing() -> None:
    svc = AgendaService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    assert await svc._next_position(uuid4()) == 0
    svc2 = AgendaService(_QueueSession(executes=[res(4)]))  # type: ignore[arg-type]
    assert await svc2._next_position(uuid4()) == 5


async def test_add_freetext(audit_calls: list[dict[str, Any]]) -> None:
    """Add a free-text item.

    The fake session returns, in order: the meeting, no maximum position (so the item gets
    0), the meeting of `list()` and no items.
    """
    m = _meeting()
    sess = _QueueSession(
        executes=[
            res(m),
            res(None),
            res(m),
        ],
        scalars_q=[[]],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.add(m.id, title="  Begrüßung  ", actor="mgr")
    assert sess.added[0].title == "Begrüßung"
    assert sess.committed == 1
    [entry] = audit_calls
    assert entry["action"].value == "agenda_item_add"
    assert entry["data"]["applicationId"] is None
    assert entry["data"]["nonPublic"] is False


async def test_add_after_close_conflicts() -> None:
    """A closed meeting takes no new agenda item."""
    m = _meeting(status="closed")
    sess = _QueueSession(executes=[res(m)])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).add(m.id, title="spät")  # type: ignore[arg-type]
    assert ei.value.code == "meeting_closed"
    assert sess.added == []


async def test_add_application_not_found() -> None:
    m = _meeting()
    sess = _QueueSession(executes=[res(m)], get_q=[None])
    svc = AgendaService(sess)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.add(m.id, application_id=uuid4())


async def test_add_application_not_in_vote_state() -> None:
    """Refuse an application outside the vote state.

    The snapshot names another Gremium or none, so the add conflicts.
    """
    m = _meeting()
    app = _app_row(state_id=uuid4(), vote_gremium_id=uuid4())
    sess = _QueueSession(executes=[res(m)], get_q=[app])
    svc = AgendaService(sess)  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.add(m.id, application_id=app.id)


async def test_add_application_new(audit_calls: list[dict[str, Any]]) -> None:
    """Add a new application item.

    The fake session returns, in order: the meeting, no existing item, no maximum position,
    the meeting of `list()` and no items. A system add without an actor is audited too.
    """
    m = _meeting()
    gid = m.gremium_id
    state = _state_row(gremium_id=gid)
    app = _app_row(state_id=state.id, vote_gremium_id=gid)
    sess = _QueueSession(
        executes=[
            res(m),
            res(),
            res(None),
            res(m),
        ],
        scalars_q=[
            [],
        ],
        get_q=[app],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.add(m.id, application_id=app.id)
    assert sess.added and sess.added[0].application_id == app.id
    assert sess.committed == 1
    [entry] = audit_calls
    assert entry["actor"] is None
    assert entry["data"]["applicationId"] == str(app.id)


async def test_add_application_already_present() -> None:
    """Add nothing for an application already on the agenda.

    The fake session returns, in order: the meeting, the existing item, the meeting of
    `list()` and no items.
    """
    m = _meeting()
    gid = m.gremium_id
    state = _state_row(gremium_id=gid)
    app = _app_row(state_id=state.id, vote_gremium_id=gid)
    sess = _QueueSession(
        executes=[
            res(m),
            res(uuid4()),
            res(m),
        ],
        scalars_q=[
            [],
        ],
        get_q=[app],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.add(m.id, application_id=app.id)
    assert sess.added == []
    assert sess.committed == 0


async def test_remove_existing_and_missing(audit_calls: list[dict[str, Any]]) -> None:
    """Remove an existing item and ignore a missing one.

    The session answers `_meeting`, the item lookup, the votes of the item (none), the
    `_meeting` of `list()` and no items. A missing item causes no delete and no commit.
    """
    m = _meeting()
    item = _agenda_item()
    sess = _QueueSession(
        executes=[res(m), res(item), res(), res(m)],
        scalars_q=[[]],
    )
    svc = AgendaService(sess)  # type: ignore[arg-type]
    await svc.remove(m.id, item.id, actor="mgr", may_delete_votes=True)
    assert sess.deleted == [item]
    assert sess.committed == 1
    [entry] = audit_calls
    assert entry["action"].value == "agenda_item_remove"
    assert entry["data"]["deletedVoteIds"] == []

    sess2 = _QueueSession(
        executes=[res(m), res(), res(m)],
        scalars_q=[[]],
    )
    svc2 = AgendaService(sess2)  # type: ignore[arg-type]
    await svc2.remove(m.id, uuid4(), actor="mgr", may_delete_votes=True)
    assert sess2.deleted == []
    assert sess2.committed == 0


async def test_remove_deletes_draft_and_cancelled_votes(
    audit_calls: list[dict[str, Any]],
) -> None:
    """The vote FK no longer cascades, so the remove deletes these votes itself."""
    from types import SimpleNamespace

    m = _meeting(status="live")
    item = _agenda_item()
    draft = SimpleNamespace(
        id=uuid4(),
        status="draft",
        application_id=None,
        meeting_id=m.id,
        agenda_item_id=item.id,
        eligible_group=str(m.gremium_id),
    )
    sess = _QueueSession(executes=[res(m), res(item), res(draft), res(m)], scalars_q=[[]])
    await AgendaService(sess).remove(m.id, item.id, actor="mgr", may_delete_votes=True)  # type: ignore[arg-type]
    assert sess.deleted == [draft, item]
    assert [c["action"].value for c in audit_calls] == ["vote_delete", "agenda_item_remove"]
    assert audit_calls[1]["data"]["deletedVoteIds"] == [str(draft.id)]


@pytest.mark.parametrize("vote_status", ["open", "closed"])
async def test_remove_with_open_or_closed_vote_conflicts(vote_status: str) -> None:
    """An item with an open or closed vote stays on the agenda."""
    from types import SimpleNamespace

    m = _meeting(status="live")
    item = _agenda_item()
    vote = SimpleNamespace(id=uuid4(), status=vote_status)
    sess = _QueueSession(executes=[res(m), res(item), res(vote)])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).remove(m.id, item.id, actor="mgr", may_delete_votes=True)  # type: ignore[arg-type]
    assert ei.value.code == "agenda_item_has_vote"
    assert sess.deleted == []
    assert sess.committed == 0


async def test_remove_after_close_conflicts() -> None:
    m = _meeting(status="closed")
    sess = _QueueSession(executes=[res(m)])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).remove(m.id, uuid4(), actor="mgr", may_delete_votes=True)  # type: ignore[arg-type]
    assert ei.value.code == "meeting_closed"


def _member(*, sub: str = "sub-1", display_name: str = "Alice") -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=uuid4(), sub=sub, display_name=display_name, email=f"{sub}@x")


async def test_attendance_meeting_not_found() -> None:
    svc = AttendanceService(_QueueSession(executes=[res()]))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc._meeting(uuid4())


async def test_attendance_members() -> None:
    gid = uuid4()
    m1, m2 = _member(sub="a"), _member(sub="b")
    sess = _QueueSession(executes=[res(m1, m2)])
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    out = await svc.members(gid)
    assert [o.principal_id for o in out] == [m1.id, m2.id]


async def test_roster_maps_records_and_self() -> None:
    """Map the records and the own row on the roster.

    The fake session returns, in order: the meeting, the current members and the attendance
    records. A member without a record has no status.
    """
    from types import SimpleNamespace

    meeting = _meeting()
    member = _member(sub="me", display_name="Me")
    other = _member(sub="other", display_name="Other")
    rec = SimpleNamespace(principal_id=member.id, status="present", source="self", note=None)
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member, other),
            res(rec),
        ]
    )
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    out = await svc.roster(meeting.id, "me")
    by_pid = {o.principal_id: o for o in out}
    assert by_pid[member.id].status == "present"
    assert by_pid[member.id].is_self is True
    assert by_pid[other.id].status is None
    assert by_pid[other.id].is_self is False


async def test_set_self_not_member_forbidden() -> None:
    """Refuse an own report of a non-member.

    The fake session returns, in order: the meeting and the current members, without the
    requester.
    """
    meeting = _meeting(status="live")
    member = _member(sub="someone-else")
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member),
        ]
    )
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.set_self(meeting.id, "present", "i-am-not-a-member")


async def test_set_self_inserts_new() -> None:
    """Insert a new own report.

    The fake session returns, in order: the meeting, the current members, no existing row
    (so the upsert inserts), no delegation of the member, and the meeting, the members and
    the records of the roster.
    """
    meeting = _meeting(status="live")
    member = _member(sub="me")
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member),
            res(),
            res(),
            res(meeting),
            res(member),
            res(),
        ]
    )
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    out = await svc.set_self(meeting.id, "present", "me")
    assert sess.added and sess.added[0].status == "present"
    assert sess.added[0].source == "self"
    assert out[0].principal_id == member.id


async def test_set_self_updates_existing() -> None:
    """Update an existing own report.

    An older own report with "absent" moves to an allowed status. The fake session returns,
    in order: the meeting, the current members, the existing row, no delegation of the
    member, and the meeting, the members and the records of the roster. The existing row
    gets a principal id, so the roster mapping works.
    """
    from types import SimpleNamespace

    meeting = _meeting(status="live")
    member = _member(sub="me")
    existing = SimpleNamespace(status="absent", source="self", note=None)
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member),
            res(existing),
            res(),
            res(meeting),
            res(member),
            res(existing),
        ]
    )
    existing.principal_id = member.id
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    await svc.set_self(meeting.id, "present", "me")
    assert existing.status == "present"
    assert existing.source == "self"
    assert existing.note is None


async def test_set_for_not_member_not_found() -> None:
    """Answer 404 for a lead report on a non-member.

    The fake session returns, in order: the meeting and the current members.
    """
    meeting = _meeting(status="live")
    member = _member()
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member),
        ]
    )
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.set_for(meeting.id, uuid4(), "absent", "lead-sub")


async def test_set_for_corrects_a_former_member_of_a_closed_meeting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Correct the record of a former member after the close, without a delegation check.

    The fake session returns, in order: the meeting, the current members (not the
    person), no delegation of the person and the record of the person. The recount and
    the roster have their own tests.
    """
    meeting = _meeting(status="closed")
    former = _member(sub="former")
    existing = SimpleNamespace(principal_id=former.id, status="absent", source="self", note=None)
    sess = _QueueSession(executes=[res(meeting), res(_member()), res(), res(existing)])

    async def _no_seat(*_a: object, **_kw: object) -> bool:
        raise AssertionError("a correction after the close frees no pool seat")

    async def _nothing(*_a: object, **_kw: object) -> list[object]:
        return []

    monkeypatch.setattr("app.modules.meetings.attendance_service.release_pool_seat", _no_seat)
    monkeypatch.setattr(AttendanceService, "_recount", _nothing)
    monkeypatch.setattr(AttendanceService, "roster", _nothing)
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    await svc.set_for(meeting.id, former.id, "present", "lead-sub")
    assert existing.status == "present"
    assert existing.source == "lead"


async def test_set_for_unknown_person_of_a_closed_meeting_not_found() -> None:
    """Answer 404 for a person without membership, delegation and record."""
    meeting = _meeting(status="closed")
    sess = _QueueSession(executes=[res(meeting), res(_member()), res(), res()])
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.set_for(meeting.id, uuid4(), "absent", "lead-sub")


async def test_set_for_ok() -> None:
    """Store a lead report.

    The fake session returns, in order: the meeting, the current members, no existing row
    (so the upsert inserts), and the meeting, the members and the records of the roster.
    """
    meeting = _meeting(status="live")
    member = _member(sub="target")
    sess = _QueueSession(
        executes=[
            res(meeting),
            res(member),
            res(),
            res(meeting),
            res(member),
            res(),
        ]
    )
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    out = await svc.set_for(meeting.id, member.id, "excused", "lead-sub")
    assert sess.added[0].source == "lead"
    assert sess.added[0].status == "excused"
    assert out[0].principal_id == member.id


def test_router_di_factories() -> None:
    """Build the router dependencies.

    Without a broker or a locker on the app state the factories fall back to the router
    singletons. With a broker on the state the factory returns exactly that broker. Both
    voting factories take the flow dispatcher, so the override in `app.main` reaches the
    live-vote routes too.
    """
    from types import SimpleNamespace

    fake_app = SimpleNamespace(state=SimpleNamespace())
    req = SimpleNamespace(app=fake_app)
    ws = SimpleNamespace(app=fake_app)
    assert get_broker_rest(req) is router_mod._FALLBACK_BROKER  # type: ignore[arg-type]
    assert get_broker_ws(ws) is router_mod._FALLBACK_BROKER  # type: ignore[arg-type]
    assert get_locker_ws(ws) is router_mod._FALLBACK_LOCKER  # type: ignore[arg-type]

    broker = InMemoryBroker()
    locker = InMemoryLocker()
    fake_app2 = SimpleNamespace(state=SimpleNamespace(broker=broker, locker=locker))
    req2 = SimpleNamespace(app=fake_app2)
    ws2 = SimpleNamespace(app=fake_app2)
    assert get_broker_rest(req2) is broker  # type: ignore[arg-type]
    assert get_broker_ws(ws2) is broker  # type: ignore[arg-type]
    assert get_locker_ws(ws2) is locker  # type: ignore[arg-type]

    sess = object()
    assert isinstance(get_meeting_service(sess, broker), MeetingService)  # type: ignore[arg-type]
    assert isinstance(get_meeting_service_ws(sess, broker), MeetingService)  # type: ignore[arg-type]
    assert isinstance(get_attendance_service(sess), AttendanceService)  # type: ignore[arg-type]
    assert isinstance(get_agenda_service(sess), AgendaService)  # type: ignore[arg-type]
    flow_dispatcher = NullActionDispatcher()
    rest_voting = get_voting_service(sess, flow_dispatcher)  # type: ignore[arg-type]
    ws_voting = get_voting_service_ws(sess, flow_dispatcher)  # type: ignore[arg-type]
    assert rest_voting.dispatcher is flow_dispatcher
    assert ws_voting.dispatcher is flow_dispatcher


def _meeting_out(
    *,
    status: str = "live",
    can_write: bool = True,
    can_manage_votes: bool = True,
    gremium_id: UUID | None = None,
    is_protokollant: bool = True,
) -> Any:
    from app.modules.livevote.schemas import MeetingOut

    return MeetingOut(
        id=uuid4(),
        gremiumId=gremium_id or uuid4(),
        title="GV",
        status=status,  # type: ignore[arg-type]
        createdAt=datetime(2026, 6, 8, tzinfo=UTC),
        canWrite=can_write,
        canManageVotes=can_manage_votes,
        isProtokollant=is_protokollant,
    )


class _FakeMeetingService:
    """MeetingService double for the router tests with only the used methods."""

    def __init__(self) -> None:
        self.session = _QueueSession()
        self._can_manage = True
        self._meeting_out = _meeting_out()
        self.created: list[Any] = []
        self.deleted: list[Any] = []
        self.broadcasts = 0
        self.agenda_pings: list[UUID] = []
        self.list_calls: list[dict[str, Any]] = []

    async def can_manage(self, gremium_id: UUID, principal: Principal) -> bool:
        return self._can_manage

    async def can_edit_settings(self, gremium_id: UUID, principal: Principal) -> bool:
        return self._can_manage

    async def create(self, payload: Any, principal: Principal) -> Any:
        out = _meeting_out(status="planned")
        self.created.append(out)
        return out

    async def list(
        self, principal: Principal, gremium_id: UUID | None = None, **kw: Any
    ) -> list[Any]:
        self.list_calls.append({"gremium_id": gremium_id, **kw})
        return [self._meeting_out]

    async def list_timeline(self, principal: Principal, **kw: Any) -> Any:
        from app.modules.livevote.schemas import MeetingPage

        return MeetingPage(items=[self._meeting_out], nextCursor=None)

    async def list_filter_gremien(self, principal: Principal) -> list[Any]:
        from app.modules.livevote.schemas import MeetingGremiumOut

        return [MeetingGremiumOut(id=uuid4(), name="StuPa")]

    async def assert_can_read(self, meeting_id: UUID, principal: Principal) -> None:
        return None

    async def get(self, meeting_id: UUID, principal: Principal | None = None) -> Any:
        return self._meeting_out

    async def can_write_meeting(self, meeting_id: UUID, principal: Principal) -> bool:
        return self._meeting_out.can_write

    async def assert_can_run_votes(self, meeting_id: UUID, principal: Principal) -> None:
        if not self._meeting_out.is_protokollant:
            raise ForbiddenError("only the protokollant may open or close a vote")

    async def delete(self, meeting_id: UUID, principal: Principal) -> None:
        self.deleted.append(meeting_id)

    async def patch(self, meeting_id: UUID, payload: Any, principal: Principal) -> Any:
        return self._meeting_out

    async def broadcast_state(self, meeting_id: UUID, principal: Principal) -> None:
        self.broadcasts += 1

    async def broadcast_agenda(self, meeting_id: UUID, item_id: UUID) -> None:
        self.agenda_pings.append(item_id)

    async def agenda_item_has_vote(self, item_id: UUID) -> bool:
        return False

    async def application_state_kind(self, application_id: UUID) -> str | None:
        return "vote"

    async def application_vote_gremium(self, application_id: UUID) -> UUID | None:
        """Return the Gremium of the meeting as the snapshot, unless a test overrides it."""
        return self._meeting_out.gremium_id

    async def gremium_quorum_percent(self, gremium_id: UUID) -> int | None:
        return None

    async def gremium_quorum_min_present(self, gremium_id: UUID) -> int | None:
        return None

    async def gremium_repeat_quorum_percent(self, gremium_id: UUID) -> int | None:
        return None

    async def guests_vote_allowed(self, gremium_id: UUID) -> bool:
        return True

    async def vote_eligible_count(self, gremium_id: UUID) -> int:
        return 7


class _FakeAttendanceService:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def members(self, gremium_id: UUID) -> list[Any]:
        from app.modules.meetings.schemas import MeetingMemberOut

        return [MeetingMemberOut(principalId=uuid4(), displayName="A", email="a@x")]

    async def roster(self, meeting_id: UUID, requester_sub: str, **kw: Any) -> list[Any]:
        self.calls.append("roster")
        self.kwargs = kw
        return []

    async def set_self(
        self, meeting_id: UUID, status: Any, requester_sub: str, **kw: Any
    ) -> list[Any]:
        self.calls.append("set_self")
        self.kwargs = kw
        return []

    async def set_for(
        self, meeting_id: UUID, principal_id: UUID, status: Any, requester_sub: str, **kw: Any
    ) -> list[Any]:
        self.calls.append("set_for")
        self.kwargs = kw
        return []

    async def reset(self, meeting_id: UUID, principal_id: UUID, requester_sub: str) -> list[Any]:
        self.calls.append("reset")
        return []


class _FakeAgendaService:
    def __init__(self) -> None:
        from types import SimpleNamespace

        self.item_row = SimpleNamespace(id=uuid4(), application_id=None)
        self.calls: list[str] = []
        self.actors: list[str] = []

    async def list(self, meeting_id: UUID) -> list[Any]:
        self.calls.append("list")
        return []

    async def assignable(self, meeting_id: UUID) -> list[Any]:
        self.calls.append("assignable")
        return []

    async def item(self, meeting_id: UUID, item_id: UUID) -> Any:
        return self.item_row

    async def add(
        self,
        meeting_id: UUID,
        application_id,
        title,
        non_public=False,
        *,
        actor,
        description=None,
        estimated_minutes=None,
    ) -> list[Any]:
        self.calls.append("add")
        self.actors.append(actor)
        return []

    async def remove(
        self, meeting_id: UUID, item_id: UUID, *, actor: str, may_delete_votes: bool
    ) -> list[Any]:
        self.calls.append("remove")
        self.actors.append(actor)
        self.may_delete_votes = may_delete_votes
        return []

    async def reorder(self, meeting_id: UUID, item_ids: list[UUID], *, actor: str) -> list[Any]:
        self.calls.append("reorder")
        self.actors.append(actor)
        return []

    async def set_body(
        self, meeting_id, item_id, body=None, title=None, non_public=None, *, actor
    ) -> list[Any]:
        self.calls.append("set_body")
        self.actors.append(actor)
        return []

    async def set_done(self, meeting_id, item_id, *, done, actor) -> list[Any]:
        self.calls.append(f"set_done:{done}")
        self.actors.append(actor)
        return []


class _FakeVotingService:
    def __init__(self) -> None:
        from types import SimpleNamespace

        self.created: list[Any] = []
        self.deleted: list[Any] = []
        self._vote = SimpleNamespace(id=uuid4(), meeting_id=None)

    async def create_internal(
        self, application_id, payload, *, meeting_id, agenda_item_id, planned_ok=False, actor=None
    ):
        self.created.append((application_id, meeting_id, agenda_item_id))
        self.actor = actor
        self.planned_ok = planned_ok
        self.last_payload = payload
        return self._vote

    async def open(self, vote_id, *, now, actor=None, eligible_count=None):
        self.opened_eligible = eligible_count
        from app.modules.voting.schemas import TallyOut, VoteOut
        from app.shared.config_schemas import VoteConfig

        return VoteOut(
            id=vote_id,
            applicationId=uuid4(),
            meetingId=None,
            eligibleGroup="g",
            config=VoteConfig.model_validate({"options": ["yes", "no"], "majorityRule": "simple"}),
            status="open",
            secret=False,
            tally=TallyOut(counts={}, eligible=0, quorumMet=True),
        )

    async def lock_deletable(self, vote_id, *, meeting_id):
        return SimpleNamespace(id=vote_id, meeting_id=meeting_id, status="draft")

    async def delete(self, vote_id, *, meeting_id, actor, commit=True):
        self.deleted.append((vote_id, meeting_id, actor))


@pytest.fixture
def fakes() -> dict[str, Any]:
    return {
        "meeting": _FakeMeetingService(),
        "attendance": _FakeAttendanceService(),
        "agenda": _FakeAgendaService(),
        "voting": _FakeVotingService(),
    }


@pytest.fixture
def app(fakes: dict[str, Any]) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_meeting_service] = lambda: fakes["meeting"]
    application.dependency_overrides[get_attendance_service] = lambda: fakes["attendance"]
    application.dependency_overrides[get_agenda_service] = lambda: fakes["agenda"]
    application.dependency_overrides[get_voting_service] = lambda: fakes["voting"]
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _login(app: FastAPI, *perms: str, roles: list[str] | None = None) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="p", permissions=set(perms), roles=roles or []
    )


def test_create_meeting_requires_auth(client: TestClient) -> None:
    assert client.post("/api/meetings", json={}).status_code == 401


def test_create_meeting_ok_schedules_mail(app: FastAPI, client: TestClient) -> None:
    _login(app)
    body = {
        "gremiumId": str(uuid4()),
        "title": "GV",
        "date": "2026-06-20",
        "startTime": "18:00:00",
    }
    r = client.post("/api/meetings", json=body)
    assert r.status_code == 200
    assert r.json()["status"] == "planned"


def test_list_meeting_members_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._can_manage = False
    _login(app, "x")
    r = client.get(f"/api/committees/{uuid4()}/meeting-members")
    assert r.status_code == 403
    assert r.headers["content-type"] == "application/problem+json"


def test_list_meeting_members_ok(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get(f"/api/committees/{uuid4()}/meeting-members")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_list_meetings_ok(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get("/api/meetings")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_list_meetings_passes_the_date_range(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.get("/api/meetings?dateFrom=2026-09-28&dateTo=2026-11-08")
    assert r.status_code == 200
    assert fakes["meeting"].list_calls == [
        {"gremium_id": None, "date_from": date(2026, 9, 28), "date_to": date(2026, 11, 8)}
    ]


def test_list_meetings_refuses_an_inverted_range(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get("/api/meetings?dateFrom=2026-11-08&dateTo=2026-09-28")
    assert r.status_code == 422
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["code"] == "invalid_date_range"


def test_list_meetings_timeline_ok(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get("/api/meetings/timeline?direction=upcoming&limit=5")
    assert r.status_code == 200
    assert r.json()["nextCursor"] is None


def test_list_meeting_filter_gremien_ok(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get("/api/meetings/committees")
    assert r.status_code == 200
    assert r.json()[0]["name"] == "StuPa"


def test_get_meeting_ok(app: FastAPI, client: TestClient) -> None:
    _login(app)
    r = client.get(f"/api/meetings/{uuid4()}")
    assert r.status_code == 200


def test_delete_meeting_ok(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    mid = uuid4()
    r = client.delete(f"/api/meetings/{mid}")
    assert r.status_code == 204
    assert fakes["meeting"].deleted == [mid]


def test_patch_meeting_non_live(app: FastAPI, client: TestClient, fakes) -> None:
    """Patch a meeting that does not go live.

    The fake patch returns `live` by default; a status that is not live skips the protocol
    branch.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status="planned")
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}", json={"status": "planned"})
    assert r.status_code == 200
    assert r.json()["status"] == "planned"


def test_patch_meeting_going_live_creates_protocol(
    app: FastAPI, client: TestClient, fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Create the protocol when the meeting goes live.

    The fake patch returns `live`, so the router creates the protocol and reads the meeting
    again.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status="live")

    class _FakeProtocolService:
        def __init__(self, session: Any) -> None:
            self.session = session

        async def get_or_create(self, meeting_id: UUID, *, author: str) -> Any:
            return object()

    import app.modules.protocol.service as protocol_service_mod

    monkeypatch.setattr(protocol_service_mod, "ProtocolService", _FakeProtocolService)
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}", json={"status": "live"})
    assert r.status_code == 200
    assert r.json()["status"] == "live"


def test_list_attendance_ok(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.get(f"/api/meetings/{uuid4()}/attendance")
    assert r.status_code == 200
    assert "roster" in fakes["attendance"].calls


def test_set_own_attendance_ok(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/attendance/me", json={"status": "present"})
    assert r.status_code == 200
    assert "set_self" in fakes["attendance"].calls


def test_set_member_attendance_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/attendance/{uuid4()}", json={"status": "absent"})
    assert r.status_code == 403


def test_set_member_attendance_ok(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/attendance/{uuid4()}", json={"status": "present"})
    assert r.status_code == 200
    assert "set_for" in fakes["attendance"].calls


def test_list_attendance_passes_lead_flag(app: FastAPI, client: TestClient, fakes) -> None:
    """The roster gets ``can_write`` so it can show the note to the lead."""
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    assert client.get(f"/api/meetings/{uuid4()}/attendance").status_code == 200
    assert fakes["attendance"].kwargs == {"can_write": True}


def test_set_own_attendance_absent_is_422(app: FastAPI, client: TestClient, fakes) -> None:
    """A member reports only present or excused."""
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/attendance/me", json={"status": "absent"})
    assert r.status_code == 422
    assert "set_self" not in fakes["attendance"].calls


def test_set_own_attendance_note_needs_excused(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.put(
        f"/api/meetings/{uuid4()}/attendance/me", json={"status": "present", "note": "x"}
    )
    assert r.status_code == 422


def test_set_own_attendance_note_too_long(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.put(
        f"/api/meetings/{uuid4()}/attendance/me",
        json={"status": "excused", "note": "x" * 501},
    )
    assert r.status_code == 422


def test_set_own_attendance_passes_note(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.put(
        f"/api/meetings/{uuid4()}/attendance/me",
        json={"status": "excused", "note": "  ill  "},
    )
    assert r.status_code == 200
    assert fakes["attendance"].kwargs == {
        "note": "ill",
        "replace_note": True,
        "can_write": False,
    }


def test_set_own_attendance_without_note_keeps_it(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/attendance/me", json={"status": "excused"})
    assert r.status_code == 200
    assert fakes["attendance"].kwargs["replace_note"] is False
    assert fakes["attendance"].kwargs["note"] is None


def test_set_member_attendance_null_note_clears(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    r = client.put(
        f"/api/meetings/{uuid4()}/attendance/{uuid4()}",
        json={"status": "excused", "note": None},
    )
    assert r.status_code == 200
    assert fakes["attendance"].kwargs == {"note": None, "replace_note": True}


def test_reset_member_attendance_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/attendance/{uuid4()}")
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/problem+json")
    assert "reset" not in fakes["attendance"].calls


def test_reset_member_attendance_ok(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/attendance/{uuid4()}")
    assert r.status_code == 200
    assert "reset" in fakes["attendance"].calls


def test_list_agenda_ok(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.get(f"/api/meetings/{uuid4()}/agenda")
    assert r.status_code == 200
    assert "list" in fakes["agenda"].calls


def test_list_assignable_ok(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.get(f"/api/meetings/{uuid4()}/agenda/assignable")
    assert r.status_code == 200
    assert "assignable" in fakes["agenda"].calls


def test_add_agenda_item_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/agenda", json={"title": "TOP"})
    assert r.status_code == 403


def test_add_agenda_item_ok(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/agenda", json={"title": "TOP"})
    assert r.status_code == 200
    assert "add" in fakes["agenda"].calls


def test_remove_agenda_item_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/agenda/{uuid4()}")
    assert r.status_code == 403


@pytest.mark.parametrize("can_manage_votes", [True, False])
def test_remove_agenda_item_ok(
    app: FastAPI, client: TestClient, fakes, can_manage_votes: bool
) -> None:
    """Remove an agenda item.

    The vote right decides whether the remove may delete the votes of the item.
    """
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True, can_manage_votes=can_manage_votes)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/agenda/{uuid4()}")
    assert r.status_code == 200
    assert "remove" in fakes["agenda"].calls
    assert fakes["agenda"].may_delete_votes is can_manage_votes


def test_reorder_agenda_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/agenda/order", json={"itemIds": [str(uuid4())]})
    assert r.status_code == 403


def test_reorder_agenda_ok(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=True)
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/agenda/order", json={"itemIds": [str(uuid4())]})
    assert r.status_code == 200
    assert "reorder" in fakes["agenda"].calls


def test_set_agenda_body_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}/agenda/{uuid4()}", json={"body": "x"})
    assert r.status_code == 403


def test_set_agenda_body_passes_the_state_rules_to_the_service(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """Pass the state rules of the agenda text to the service.

    The service owns the state rules: a planned meeting reaches it, and the service decides
    on the 409.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status="planned", can_write=True)

    async def _refuse(*_a: Any, **_kw: Any) -> list[Any]:
        raise ConflictError("not started", code="meeting_not_started")

    fakes["agenda"].set_body = _refuse
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}/agenda/{uuid4()}", json={"body": "x"})
    assert r.status_code == 409
    assert r.json()["code"] == "meeting_not_started"
    assert fakes["meeting"].broadcasts == 0


def test_set_agenda_body_ok_broadcasts(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_write=True)
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}/agenda/{uuid4()}", json={"title": "Rename"})
    assert r.status_code == 200
    assert "set_body" in fakes["agenda"].calls
    assert fakes["meeting"].broadcasts == 1
    assert fakes["meeting"].agenda_pings == []


def test_set_agenda_body_text_only_sends_agenda_changed(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """Send `agenda_changed` and no `meeting_state` for a save of the text alone.

    Every follower reads the meeting, the protocol and the navigation counts again on
    `meeting_state`. The protokollant saves on every pause in typing, so that burst of
    reads must not follow a text save.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_write=True)
    _login(app)
    item_id = uuid4()
    r = client.patch(f"/api/meetings/{uuid4()}/agenda/{item_id}", json={"body": "x"})
    assert r.status_code == 200
    assert fakes["meeting"].broadcasts == 0
    assert fakes["meeting"].agenda_pings == [item_id]


@pytest.mark.parametrize(
    ("status", "keeper", "is_keeper", "body", "code"),
    [
        ("live", True, False, {"body": "x"}, 403),
        ("live", True, False, {"title": "Rename"}, 200),
        ("live", True, True, {"body": "x"}, 200),
        ("live", False, False, {"body": "x"}, 200),
        ("planned", True, False, {"body": "x"}, 200),
        ("closed", True, False, {"body": "x"}, 200),
    ],
)
def test_set_agenda_body_live_only_the_protokollant_writes(
    app: FastAPI,
    client: TestClient,
    fakes,
    status: str,
    keeper: bool,
    is_keeper: bool,
    body: dict[str, str],
    code: int,
) -> None:
    """Let only the protokollant write the text of a live meeting.

    In a live meeting with a protokollant the lead keeps the agenda but not the text.
    """
    out = _meeting_out(status=status, can_write=True, is_protokollant=is_keeper)
    fakes["meeting"]._meeting_out = out.model_copy(
        update={"protokollant_id": uuid4() if keeper else None}
    )
    _login(app)
    r = client.patch(f"/api/meetings/{uuid4()}/agenda/{uuid4()}", json=body)
    assert r.status_code == code
    if code == 403:
        assert r.json()["code"] == "not_protokollant"
        assert "set_body" not in fakes["agenda"].calls


def test_open_vote_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_manage_votes=False)
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 403


def test_open_vote_not_live_conflict(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(status="planned", can_manage_votes=True)
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 409
    assert r.json()["code"] == "meeting_not_started"


def test_open_vote_freetext_top_ok(app: FastAPI, client: TestClient, fakes) -> None:
    """Open a vote on a free-text item.

    An `application_id` of None marks free text and skips the application branches.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={"agendaItemId": str(uuid4()), "question": "Pass?"},
    )
    assert r.status_code == 200
    assert fakes["voting"].created


@pytest.mark.parametrize(("draft", "code"), [(False, 403), (True, 200)])
def test_only_the_protokollant_opens_a_vote(
    app: FastAPI, client: TestClient, fakes, draft: bool, code: int
) -> None:
    """The lead prepares a draft; an open vote needs the protokollant."""
    fakes["meeting"]._meeting_out = _meeting_out(status="live", is_protokollant=False)
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={"agendaItemId": str(uuid4()), "question": "Pass?", "draft": draft},
    )
    assert r.status_code == code, r.text


def test_only_the_protokollant_opens_a_prepared_vote(
    app: FastAPI, client: TestClient, fakes
) -> None:
    out, vote_id = _with_vote()
    fakes["meeting"]._meeting_out = out.model_copy(update={"is_protokollant": False})
    _login(app)
    assert client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open").status_code == 403
    assert not hasattr(fakes["voting"], "opened_eligible")


async def test_can_run_votes_is_the_protokollant_with_vote_manage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _is_keeper(_self: Any, _meeting: Any, principal: Principal) -> bool:
        return principal.sub == "keeper"

    monkeypatch.setattr(MeetingService, "_is_protokollant", _is_keeper)
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    m = _meeting(status="live")
    keeper = Principal(sub="keeper", permissions=set(), roles=[])
    capped = Principal(
        sub="keeper", permissions=set(), roles=[], scope_permissions=frozenset({"protocol.write"})
    )
    assert await svc.can_run_votes(m, keeper)
    assert not await svc.can_run_votes(m, capped)
    assert not await svc.can_run_votes(m, _admin())


def test_open_vote_application_top_with_quorum_and_eligible(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """Open a vote on an application item with the server roster.

    The router must ignore a client `eligibleCount`, because the quorum denominator always
    comes from the real roster. The fake `vote_eligible_count` returns 7, and the body tries 9.
    """
    from types import SimpleNamespace

    fakes["agenda"].item_row = SimpleNamespace(id=uuid4(), application_id=uuid4())
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={
            "agendaItemId": str(uuid4()),
            "eligibleCount": 9,
        },
    )
    assert r.status_code == 200
    assert fakes["voting"].last_payload.eligible_count == 7


def test_open_vote_refuses_a_quorum_on_one_vote_422(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """(spec 000935): the body of a vote takes no quorum in percent."""
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={"agendaItemId": str(uuid4()), "quorumPercent": 0},
    )
    assert r.status_code == 422
    assert r.headers["content-type"] == "application/problem+json"


def test_open_vote_application_already_has_vote_conflict(
    app: FastAPI, client: TestClient, fakes
) -> None:
    from types import SimpleNamespace

    fakes["agenda"].item_row = SimpleNamespace(id=uuid4(), application_id=uuid4())
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)

    async def _has_vote(item_id: UUID) -> bool:
        return True

    fakes["meeting"].agenda_item_has_vote = _has_vote
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 409


def test_open_vote_application_not_in_vote_state_conflict(
    app: FastAPI, client: TestClient, fakes
) -> None:
    from types import SimpleNamespace

    fakes["agenda"].item_row = SimpleNamespace(id=uuid4(), application_id=uuid4())
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)

    async def _kind(application_id: UUID) -> str | None:
        return "normal"

    fakes["meeting"].application_state_kind = _kind
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 409


def test_open_vote_stale_agenda_item_of_another_gremium_conflict(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """A meeting of a Gremium that does not decide the vote state cannot vote (409)."""
    from types import SimpleNamespace

    fakes["agenda"].item_row = SimpleNamespace(id=uuid4(), application_id=uuid4())
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)

    async def _other(application_id: UUID) -> UUID | None:
        return uuid4()

    fakes["meeting"].application_vote_gremium = _other
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 409
    assert r.json()["code"] == "vote_gremium_mismatch"


async def test_application_vote_gremium() -> None:
    gid = uuid4()
    svc = MeetingService(_QueueSession(scalar_q=[gid]))  # type: ignore[arg-type]
    assert await svc.application_vote_gremium(uuid4()) == gid


def test_open_vote_default_quorum_from_gremium(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(status="live", can_manage_votes=True)

    async def _quorum(gremium_id: UUID) -> int | None:
        return 60

    fakes["meeting"].gremium_quorum_percent = _quorum
    _login(app)
    r = client.post(f"/api/meetings/{uuid4()}/votes", json={"agendaItemId": str(uuid4())})
    assert r.status_code == 200


@pytest.mark.parametrize("status", ["planned", "live"])
def test_prepare_vote_creates_a_draft_without_open(
    app: FastAPI, client: TestClient, fakes, status: str
) -> None:
    """A prepared question waits as a draft, also before the meeting starts."""
    fakes["meeting"]._meeting_out = _meeting_out(status=status, can_manage_votes=True)
    fakes["voting"].opened_eligible = "not called"
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={"agendaItemId": str(uuid4()), "question": "Pass?", "draft": True},
    )
    assert r.status_code == 200, r.text
    assert fakes["voting"].created
    assert fakes["voting"].planned_ok is True
    assert fakes["voting"].opened_eligible == "not called"
    assert fakes["meeting"].broadcasts == 1


def test_prepare_vote_closed_meeting_conflict(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(status="closed", can_manage_votes=True)
    _login(app)
    r = client.post(
        f"/api/meetings/{uuid4()}/votes",
        json={"agendaItemId": str(uuid4()), "draft": True},
    )
    assert r.status_code == 409
    assert r.json()["code"] == "meeting_closed"
    assert fakes["voting"].created == []


def _with_vote(
    *,
    status: str = "live",
    vote_status: str = "draft",
    guests_vote: bool = False,
    application_id: UUID | None = None,
    agenda_item_id: UUID | None = None,
    public_join: bool = False,
    guests_mode: str = "vote",
    can_manage_votes: bool = True,
) -> tuple[Any, UUID]:
    """A meeting with one vote, and the id of the vote."""
    from app.modules.livevote.schemas import MeetingVoteOut

    vote_id = uuid4()
    meeting = _meeting_out(status=status, can_manage_votes=can_manage_votes)
    vote = MeetingVoteOut(
        id=vote_id,
        applicationId=application_id,
        agendaItemId=agenda_item_id,
        status=vote_status,  # type: ignore[arg-type]
        guestsVote=guests_vote,
    )
    out = meeting.model_copy(
        update={
            "votes": [vote],
            "public_join": public_join,
            "guests_mode": guests_mode,
            "admitted_guests": 2,
        }
    )
    return out, vote_id


def test_open_prepared_vote_recounts_the_roster(app: FastAPI, client: TestClient, fakes) -> None:
    """Count the roster at the open of a prepared vote, not the roster at the create."""
    out, vote_id = _with_vote(application_id=uuid4())
    fakes["meeting"]._meeting_out = out
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 200, r.text
    assert fakes["voting"].opened_eligible == 7


def test_open_prepared_guest_vote_counts_present_and_guests(
    app: FastAPI, client: TestClient, fakes
) -> None:
    from types import SimpleNamespace

    item_id = uuid4()
    fakes["agenda"].item_row = SimpleNamespace(id=item_id, application_id=None, non_public=False)
    out, vote_id = _with_vote(guests_vote=True, agenda_item_id=item_id, public_join=True)
    fakes["meeting"]._meeting_out = out

    async def _present(meeting_id: UUID) -> int:
        return 3

    fakes["meeting"].present_member_count = _present
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 200, r.text
    assert fakes["voting"].opened_eligible == 5


@pytest.mark.parametrize(
    ("public_join", "guests_mode", "non_public"),
    [(False, "vote", False), (True, "watch", False), (True, "vote", True)],
)
def test_open_prepared_guest_vote_refused_when_guests_no_longer_vote(
    app: FastAPI,
    client: TestClient,
    fakes,
    public_join: bool,
    guests_mode: str,
    non_public: bool,
) -> None:
    from types import SimpleNamespace

    item_id = uuid4()
    fakes["agenda"].item_row = SimpleNamespace(
        id=item_id, application_id=None, non_public=non_public
    )
    out, vote_id = _with_vote(
        guests_vote=True,
        agenda_item_id=item_id,
        public_join=public_join,
        guests_mode=guests_mode,
    )
    fakes["meeting"]._meeting_out = out
    fakes["voting"].opened_eligible = "not called"
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 409
    assert r.json()["code"] == "guests_vote_unavailable"
    assert fakes["voting"].opened_eligible == "not called"


def test_open_prepared_loose_guest_vote_ok(app: FastAPI, client: TestClient, fakes) -> None:
    """A vote without an agenda item has no item visibility to check."""
    out, vote_id = _with_vote(guests_vote=True, public_join=True)
    fakes["meeting"]._meeting_out = out

    async def _present(meeting_id: UUID) -> int:
        return 0

    fakes["meeting"].present_member_count = _present
    _login(app)
    assert client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open").status_code == 200


def test_open_prepared_vote_application_left_vote_state(
    app: FastAPI, client: TestClient, fakes
) -> None:
    out, vote_id = _with_vote(application_id=uuid4())
    fakes["meeting"]._meeting_out = out

    async def _kind(application_id: UUID) -> str | None:
        return "normal"

    fakes["meeting"].application_state_kind = _kind
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 409
    assert r.json()["code"] == "application_not_in_vote_state"


@pytest.mark.parametrize(
    ("status", "code"), [("planned", "meeting_not_started"), ("closed", "meeting_closed")]
)
def test_open_prepared_vote_needs_a_live_meeting(
    app: FastAPI, client: TestClient, fakes, status: str, code: str
) -> None:
    out, vote_id = _with_vote(status=status)
    fakes["meeting"]._meeting_out = out
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 409
    assert r.json()["code"] == code


def test_open_prepared_vote_waits_for_the_open_vote(
    app: FastAPI, client: TestClient, fakes
) -> None:
    """A draft does not open while another vote of the meeting is open."""
    from app.modules.livevote.schemas import MeetingVoteOut

    out, vote_id = _with_vote()
    running = MeetingVoteOut(id=uuid4(), status="open")
    fakes["meeting"]._meeting_out = out.model_copy(update={"votes": [*out.votes, running]})
    _login(app)
    r = client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open")
    assert r.status_code == 409
    assert r.json()["code"] == "vote_open_exists"


def test_open_prepared_vote_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    out, vote_id = _with_vote(can_manage_votes=False)
    fakes["meeting"]._meeting_out = out
    _login(app)
    assert client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open").status_code == 403


def test_open_prepared_vote_unknown_vote(app: FastAPI, client: TestClient, fakes) -> None:
    out, _vote_id = _with_vote()
    fakes["meeting"]._meeting_out = out
    _login(app)
    assert client.post(f"/api/meetings/{out.id}/votes/{uuid4()}/open").status_code == 404


def test_open_prepared_vote_not_a_draft(app: FastAPI, client: TestClient, fakes) -> None:
    out, vote_id = _with_vote(vote_status="open")
    fakes["meeting"]._meeting_out = out
    _login(app)
    assert client.post(f"/api/meetings/{out.id}/votes/{vote_id}/open").status_code == 409


def test_delete_meeting_vote_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_manage_votes=False)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/votes/{uuid4()}")
    assert r.status_code == 403


@pytest.mark.parametrize("status", ["planned", "live"])
def test_delete_meeting_vote_ok(app: FastAPI, client: TestClient, fakes, status: str) -> None:
    """Delete a meeting vote.

    The service writes `vote_delete` for this actor.
    """
    fakes["meeting"]._meeting_out = _meeting_out(status=status, can_manage_votes=True)
    _login(app)
    vid = uuid4()
    r = client.delete(f"/api/meetings/{uuid4()}/votes/{vid}")
    assert r.status_code == 200
    assert fakes["voting"].deleted and fakes["voting"].deleted[0][0] == vid
    assert fakes["voting"].deleted[0][2] == "p"


def test_delete_meeting_vote_after_the_close(app: FastAPI, client: TestClient, fakes) -> None:
    """A closed meeting deletes a vote too (spec 003140)."""
    fakes["meeting"]._meeting_out = _meeting_out(status="closed", can_manage_votes=True)
    _login(app)
    r = client.delete(f"/api/meetings/{uuid4()}/votes/{uuid4()}")
    assert r.status_code == 200
    assert len(fakes["voting"].deleted) == 1


class _FakeWS:
    def __init__(self) -> None:
        self.closed_code: int | None = None
        self.accepted = False
        self.sent: list[Any] = []

    async def close(self, code: int) -> None:
        self.closed_code = code

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, data: Any) -> None:
        self.sent.append(data)


class _AuthMeetings:
    def __init__(
        self,
        *,
        raise_not_found: bool = False,
        participant: bool = True,
        manager: bool = False,
    ) -> None:
        self._raise = raise_not_found
        self._participant = participant
        self._manager = manager
        self.manage_asked: list[UUID] = []

    async def can_manage(self, gremium_id: UUID, principal: Principal) -> bool:
        self.manage_asked.append(gremium_id)
        return self._manager

    async def get(self, meeting_id: UUID, principal: Principal | None = None) -> Any:
        if self._raise:
            raise NotFoundError("nope")
        self.last = _meeting_out()
        return self.last

    async def is_participant(self, meeting_id, gremium_id, principal) -> bool:
        return self._participant


async def test_authorize_unauthenticated() -> None:
    ws = _FakeWS()
    out = await _authorize(ws, uuid4(), None, _AuthMeetings(), beamer=False)  # type: ignore[arg-type]
    assert out is None
    assert ws.closed_code == WS_UNAUTHENTICATED


async def test_authorize_not_found() -> None:
    ws = _FakeWS()
    out = await _authorize(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        _AuthMeetings(raise_not_found=True),  # type: ignore[arg-type]
        beamer=False,
    )
    assert out is None
    assert ws.closed_code == WS_NOT_FOUND


async def test_authorize_beamer_needs_manage() -> None:
    ws = _FakeWS()
    out = await _authorize(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        _AuthMeetings(),  # type: ignore[arg-type]
        beamer=True,
    )
    assert out is None
    assert ws.closed_code == WS_FORBIDDEN
    assert ws.sent and ws.sent[0]["code"] == "not_eligible"


async def test_authorize_beamer_ok() -> None:
    """Authorize the beamer.

    The gate asks for `session.manage` in the gremium of the meeting.
    """
    ws = _FakeWS()
    meetings = _AuthMeetings(manager=True)
    out = await _authorize(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        meetings,  # type: ignore[arg-type]
        beamer=True,
    )
    assert out is not None
    assert meetings.manage_asked == [meetings.last.gremium_id]


async def test_authorize_voter_not_participant() -> None:
    ws = _FakeWS()
    out = await _authorize(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        _AuthMeetings(participant=False),  # type: ignore[arg-type]
        beamer=False,
    )
    assert out is None
    assert ws.closed_code == WS_FORBIDDEN


async def test_authorize_voter_ok() -> None:
    ws = _FakeWS()
    out = await _authorize(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        _AuthMeetings(participant=True),  # type: ignore[arg-type]
        beamer=False,
    )
    assert out is not None


class _HandshakeSession:
    """Session double that counts the rollback that ends the handshake transaction."""

    def __init__(self) -> None:
        self.rollbacks = 0

    async def rollback(self) -> None:
        self.rollbacks += 1


async def test_serve_returns_early_on_unauthorized() -> None:
    """Return early from `_serve` on an unauthorized client.

    `_authorize` returns None for an unauthenticated client, so `_serve` returns before it
    calls `accept()`.
    """
    ws = _FakeWS()
    session = _HandshakeSession()
    await _serve(
        ws,  # type: ignore[arg-type]
        uuid4(),
        None,
        _AuthMeetings(),  # type: ignore[arg-type]
        SimpleNamespace(session=session),  # type: ignore[arg-type]
        object(),  # type: ignore[arg-type]
        object(),  # type: ignore[arg-type]
        beamer=False,
    )
    assert ws.accepted is False
    assert session.rollbacks == 1


async def test_serve_accepts_and_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept and run the connection.

    The reads of the handshake end their transaction before the socket opens.
    """
    ws = _FakeWS()

    class _FakeConn:
        def __init__(self, *a: Any, **kw: Any) -> None:
            self.ran = False

        async def run(self) -> None:
            self.ran = True

    monkeypatch.setattr(router_mod, "LiveVoteConnection", _FakeConn)
    session = _HandshakeSession()
    await _serve(
        ws,  # type: ignore[arg-type]
        uuid4(),
        _principal(),
        _AuthMeetings(manager=True),  # type: ignore[arg-type]
        SimpleNamespace(session=session),  # type: ignore[arg-type]
        InMemoryBroker(),
        InMemoryLocker(),
        beamer=True,
    )
    assert ws.accepted is True
    assert session.rollbacks == 1


async def test_get_ws_principal_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.livevote.router import get_ws_principal

    captured: dict[str, Any] = {}

    async def _resolve(ws: Any, session: Any, settings: Any) -> Principal:
        captured["called"] = True
        return _principal("x")

    monkeypatch.setattr(router_mod, "resolve_ws_principal", _resolve)
    out = await get_ws_principal(object(), object(), object())  # type: ignore[arg-type]
    assert captured.get("called") is True
    assert out is not None
    assert out.sub == "p"


async def test_meeting_and_beamer_socket_call_serve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.livevote.router import beamer_socket, meeting_socket

    calls: list[bool] = []

    async def _fake_serve(*a: Any, beamer: bool, **kw: Any) -> None:
        calls.append(beamer)

    monkeypatch.setattr(router_mod, "_serve", _fake_serve)
    mid = uuid4()
    await meeting_socket(object(), mid, None, object(), object(), object(), object())  # type: ignore[arg-type]
    await beamer_socket(object(), mid, None, object(), object(), object(), object())  # type: ignore[arg-type]
    assert calls == [False, True]


def _capture_broker() -> Any:
    class _Cap:
        def __init__(self) -> None:
            self.messages: list[tuple[str, dict[str, object]]] = []

        async def publish(self, channel: str, message: dict[str, object]) -> None:
            self.messages.append((channel, message))

    return _Cap()


async def test_meeting_channel_helper() -> None:
    from app.modules.livevote.service import meeting_channel

    mid = uuid4()
    assert meeting_channel(mid) == f"meeting:{mid}"


async def test_broker_publisher_all_events() -> None:
    from app.modules.voting.schemas import TallyOut, VoteClosed, VoteOut
    from app.shared.config_schemas import VoteConfig

    broker = _capture_broker()
    pub = BrokerPublisher(broker)
    mid = uuid4()
    cfg = VoteConfig.model_validate(
        {"options": ["yes", "no"], "majorityRule": "simple", "secret": False}
    )
    vote = VoteOut(
        id=uuid4(),
        applicationId=uuid4(),
        meetingId=mid,
        eligibleGroup="g",
        config=cfg,
        status="open",
        secret=False,
        tally=TallyOut(counts={"yes": 1}, eligible=2, quorumMet=True, leading="yes"),
    )
    await pub.meeting_state(_meeting_out(gremium_id=mid))
    await pub.vote_opened(vote)
    await pub.vote_tally(vote)
    await pub.vote_closed(
        VoteClosed(
            id=uuid4(),
            meetingId=mid,
            result="passed",
            tally=TallyOut(counts={"yes": 1}, eligible=2, quorumMet=True),
        )
    )
    await pub.vote_cancelled(vote)
    assert len(broker.messages) == 5
    types = {m["type"] for _, m in broker.messages}
    assert types == {
        "meeting_state",
        "vote_opened",
        "vote_tally",
        "vote_closed",
        "vote_cancelled",
    }


async def test_broker_publisher_skips_unbound_votes() -> None:
    from app.modules.voting.schemas import TallyOut, VoteClosed, VoteOut
    from app.shared.config_schemas import VoteConfig

    broker = _capture_broker()
    pub = BrokerPublisher(broker)
    cfg = VoteConfig.model_validate({"options": ["yes", "no"], "majorityRule": "simple"})
    unbound = VoteOut(
        id=uuid4(),
        applicationId=uuid4(),
        meetingId=None,
        eligibleGroup="g",
        config=cfg,
        status="open",
        secret=False,
        tally=TallyOut(counts={}, eligible=0, quorumMet=True),
    )
    await pub.vote_opened(unbound)
    await pub.vote_tally(unbound)
    await pub.vote_cancelled(unbound)
    await pub.vote_closed(
        VoteClosed(
            id=uuid4(),
            meetingId=None,
            result="passed",
            tally=TallyOut(counts={}, eligible=0, quorumMet=True),
        )
    )
    assert broker.messages == []


async def test_assert_can_read_visible_returns() -> None:
    """Return early for a visible meeting.

    `_visible_gremium_ids` gives None for an admin, so the method returns early and runs no
    delegation query.
    """
    m = _meeting()
    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    await svc.assert_can_read(m.id, _admin())


async def test_assert_can_read_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refuse the read with 403.

    `_get` gives the meeting. The pool and the delegated meetings are empty, so nothing is
    visible.
    """
    m = _meeting()

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(permissions_mod, "gremium_member_ids", _none)
    svc = MeetingService(_QueueSession(executes=[res(m), res(), res()]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.assert_can_read(m.id, _principal())


async def test_get_with_votes_and_protocol() -> None:
    """Read a meeting with its votes and its protocol.

    The fake session returns, in order: the meeting, the votes, the secret ballots,
    no admitted guests, no voting delegations of the caller, no own voted
    markers and the protocol id.
    """
    mid = uuid4()
    m = _meeting()
    m.id = mid
    vrow = _vote_row(meeting_id=mid, status="closed", result="passed", eligible=1)
    sess = _QueueSession(
        executes=[
            res(m),
            res(vrow),
            res((vrow.id, "yes")),
            res(),
            res(),
            res(),
            res(uuid4()),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    out = await svc.get(mid, _admin())
    assert out.protocol_id is not None
    assert len(out.votes) == 1
    assert out.votes[0].my_ballot is not None
    assert out.votes[0].my_ballot.cast is False


async def test_list_timeline_upcoming_with_cursor() -> None:
    """Page the upcoming timeline with a cursor.

    The fake session returns, in order: one row (within the limit), no protocol rows, the
    names and no votes.
    """
    m = _meeting(status="planned")
    ts = datetime(2026, 6, 20, 9, 0)
    cursor = _encode_cursor(datetime(2026, 6, 18, 9, 0), uuid4())
    sess = _QueueSession(
        executes=[
            res((m, ts)),
            res(),
            res((m.gremium_id, "G")),
            res(),
        ]
    )
    svc = MeetingService(sess)  # type: ignore[arg-type]
    page = await svc.list_timeline(_admin(), direction="upcoming", cursor=cursor, limit=20)
    assert [i.id for i in page.items] == [m.id]
    assert page.next_cursor is None


async def test_delete_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    _patch_gids(monkeypatch, _none)
    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.delete(m.id, _principal())


async def test_delete_finalized_requires_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuse the delete of a finalized meeting without the permission.

    The admin may manage the meeting, because the `meetings:write` scope lets
    `session.manage` through. A finalized protocol still needs `meeting.delete_finalized`,
    which no scope carries. The refusal has a stable code, so a client tells it from a
    missing right.
    """
    m = _meeting(status="closed")

    async def _final(self, _mid):
        return True

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    svc = MeetingService(_QueueSession(executes=[res(m)]))  # type: ignore[arg-type]
    admin_token = Principal(
        sub="mgr",
        roles=["admin"],
        permissions=set(ROOT_TEAM_PERMISSIONS),
        scope_permissions=frozenset({"session.manage", "protocol.write", "protocol.finalize"}),
    )
    with pytest.raises(ForbiddenError, match="delete_finalized") as err:
        await svc.delete(m.id, admin_token)
    assert err.value.code == "meeting_finalized"


async def test_delete_ok_audits(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _meeting()
    calls: list[dict[str, Any]] = []

    async def _final(self, _mid):
        return False

    async def _record(session: Any, **kw: Any) -> None:
        calls.append(kw)

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    monkeypatch.setattr(lifecycle_mod, "audit_record", _record)
    sess = _QueueSession(executes=[res(m)])
    svc = MeetingService(sess)  # type: ignore[arg-type]
    await svc.delete(m.id, _admin())
    assert sess.deleted == [m]
    assert sess.committed == 1
    assert calls[0]["data"]["finalizedProtocol"] is False
    assert calls[0]["data"]["deletedVotes"] == 0
    assert calls[0]["data"]["deletedVoteIds"] == []


async def test_delete_deletes_the_votes_and_audits_their_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The meeting delete deletes every vote of the meeting before the meeting row."""
    from app.modules.voting.service import VotingService

    m = _meeting(status="closed")
    vote_ids = [uuid4(), uuid4()]
    calls: list[dict[str, Any]] = []
    order: list[str] = []

    async def _final(self, _mid):
        return False

    async def _record(session: Any, **kw: Any) -> None:
        order.append("audit")
        calls.append(kw)

    async def _delete_votes(self, meeting_id, *, actor):
        assert (meeting_id, actor) == (m.id, "mgr")
        order.append("votes")
        return vote_ids

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    monkeypatch.setattr(lifecycle_mod, "audit_record", _record)
    monkeypatch.setattr(VotingService, "delete_for_meeting", _delete_votes)
    sess = _QueueSession(executes=[res(m)])
    await MeetingService(sess).delete(m.id, _admin())  # type: ignore[arg-type]
    assert order == ["votes", "audit"]
    assert sess.deleted == [m]
    assert sess.committed == 1
    assert calls[0]["data"]["deletedVotes"] == 2
    assert calls[0]["data"]["deletedVoteIds"] == [str(v) for v in vote_ids]


async def test_write_delete_names_the_reason_and_does_not_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Gremium delete reuses the meeting audit; the caller commits."""
    m = _meeting(status="closed")
    calls: list[dict[str, Any]] = []
    vote_id = uuid4()

    async def _record(session: Any, **kw: Any) -> None:
        calls.append(kw)

    monkeypatch.setattr(lifecycle_mod, "audit_record", _record)
    sess = _QueueSession()
    await MeetingService(sess).write_delete(  # type: ignore[arg-type]
        m, _admin(), finalized=True, deleted_votes=[vote_id], reason="gremium_deleted"
    )
    assert sess.deleted == [m]
    assert sess.committed == 0
    assert calls[0]["data"]["reason"] == "gremium_deleted"
    assert calls[0]["data"]["finalizedProtocol"] is True
    assert calls[0]["data"]["deletedVoteIds"] == [str(vote_id)]


async def test_check_deletable_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """The check runs the refusal rules only; it returns whether the protocol is final."""

    async def _final(self, _mid):
        return True

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    sess = _QueueSession(executes=[res()])
    assert await MeetingService(sess).check_deletable(_meeting(), _admin()) is True  # type: ignore[arg-type]
    assert sess.deleted == []
    assert sess.added == []


async def test_delete_forbidden_deletes_no_vote(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the manage right nothing goes, not even a vote."""
    from app.modules.voting.service import VotingService

    m = _meeting()

    async def _none(_s, _sub, _perm, now=None):
        return set()

    async def _delete_votes(self, meeting_id, *, actor):
        raise AssertionError("no vote may be deleted")

    _patch_gids(monkeypatch, _none)
    monkeypatch.setattr(VotingService, "delete_for_meeting", _delete_votes)
    sess = _QueueSession(executes=[res(m)])
    with pytest.raises(ForbiddenError):
        await MeetingService(sess).delete(m.id, _principal())  # type: ignore[arg-type]
    assert sess.deleted == []


async def test_attendance_ensure_not_closed_raises() -> None:
    """Raise for a closed meeting only; an open meeting raises no error."""
    closed = _meeting(status="closed")
    with pytest.raises(ConflictError):
        AttendanceService._ensure_not_closed(closed)
    AttendanceService._ensure_not_closed(_meeting(status="live"))


async def test_set_self_conflict_when_closed_via_service() -> None:
    closed = _meeting(status="closed")
    sess = _QueueSession(executes=[res(closed)])
    svc = AttendanceService(sess)  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.set_self(closed.id, "present", "me")
    assert sess.committed == 0


async def test_check_draft_open_reads_the_meeting_and_runs_the_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The generic open route reaches the same checks as the meeting route."""
    from app.modules.livevote import vote_open

    out = _meeting_out()
    seen: list[Any] = []

    async def _get(self: Any, meeting_id: UUID, principal: Any = None) -> Any:
        return out

    async def _checks(service: Any, agenda: Any, meeting: Any, vote_id: UUID, *, actor: str) -> int:
        seen.append((meeting, vote_id, actor))
        return 4

    monkeypatch.setattr(vote_open.MeetingService, "get", _get)
    monkeypatch.setattr(vote_open, "draft_open_checks", _checks)
    vid = uuid4()
    principal = Principal(sub="p", permissions=set(), roles=[])
    assert await vote_open.check_draft_open(_QueueSession(), out.id, vid, principal) == 4  # type: ignore[arg-type]
    assert seen == [(out, vid, "p")]


async def test_set_done_marks_the_item(audit_calls: list[dict[str, Any]]) -> None:
    """Set the done mark of an item.

    The session answers `_meeting`, the item lookup and the `_meeting` of `list()`.
    """
    m = _meeting(status="live")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_done(m.id, item.id, done=True, actor="keeper")  # type: ignore[arg-type]
    assert item.done_at is not None
    assert item.done_at.tzinfo is not None
    assert sess.committed == 1
    [entry] = audit_calls
    assert entry["action"].value == "agenda_item_done"
    assert entry["actor"] == "keeper"
    assert entry["data"]["agendaItemId"] == str(item.id)
    assert "via" not in entry["data"]


async def test_set_done_false_reopens_the_item(audit_calls: list[dict[str, Any]]) -> None:
    m = _meeting(status="planned")
    item = _agenda_item()
    item.done_at = datetime(2026, 6, 8, tzinfo=UTC)
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_done(m.id, item.id, done=False, actor="mgr")  # type: ignore[arg-type]
    assert item.done_at is None
    [entry] = audit_calls
    assert entry["action"].value == "agenda_item_reopened"


@pytest.mark.parametrize("done", [True, False])
async def test_set_done_without_change_writes_nothing(
    done: bool, audit_calls: list[dict[str, Any]]
) -> None:
    """Write nothing when the done mark does not change.

    A second tick keeps the time of the first one.
    """
    m = _meeting(status="live")
    item = _agenda_item()
    first = datetime(2026, 6, 8, tzinfo=UTC) if done else None
    item.done_at = first
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]])
    await AgendaService(sess).set_done(m.id, item.id, done=done, actor="other")  # type: ignore[arg-type]
    assert item.done_at == first
    assert audit_calls == []


async def test_set_done_after_close_with_draft_protocol_ok(
    audit_calls: list[dict[str, Any]],
) -> None:
    m = _meeting(status="closed")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(m), res(item), res(m)], scalars_q=[[]], scalar_q=["draft"])
    await AgendaService(sess).set_done(m.id, item.id, done=True, actor="mgr")  # type: ignore[arg-type]
    assert [c["actor"] for c in audit_calls] == ["mgr"]


@pytest.mark.parametrize("protocol_status", ["rendering", "final"])
async def test_set_done_after_close_with_locked_protocol_conflicts(
    protocol_status: str,
) -> None:
    m = _meeting(status="closed")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(m), res(item)], scalar_q=[protocol_status])
    with pytest.raises(ConflictError) as ei:
        await AgendaService(sess).set_done(m.id, item.id, done=True, actor="mgr")  # type: ignore[arg-type]
    assert ei.value.code == "protocol_final"
    assert item.done_at is None


async def test_set_done_item_of_other_meeting_not_found() -> None:
    m = _meeting(status="live")
    sess = _QueueSession(executes=[res(m), res()])
    with pytest.raises(NotFoundError):
        await AgendaService(sess).set_done(m.id, uuid4(), done=True, actor="mgr")  # type: ignore[arg-type]


async def test_set_done_in_tx_names_the_path(audit_calls: list[dict[str, Any]]) -> None:
    m = _meeting(status="live")
    item = _agenda_item()
    sess = _QueueSession(executes=[res(item)])
    await AgendaService(sess).set_done_in_tx(m, item.id, done=True, actor="k", via="next")  # type: ignore[arg-type]
    assert sess.committed == 0
    assert sess.flushed == 1
    assert audit_calls[0]["data"]["via"] == "next"


async def test_agenda_list_carries_the_done_time() -> None:
    m = _meeting()
    item = _agenda_item(title="Bericht")
    item.done_at = datetime(2026, 6, 8, tzinfo=UTC)
    sess = _QueueSession(executes=[res(m)], scalars_q=[[item], []])
    [out] = await AgendaService(sess).list(m.id)  # type: ignore[arg-type]
    assert out.done_at == item.done_at
    assert out.model_dump(by_alias=True)["doneAt"] == item.done_at


@pytest.mark.parametrize(
    ("status", "keeper", "is_keeper", "can_write", "expected"),
    [
        ("live", True, True, True, True),
        ("live", True, False, True, False),
        ("live", False, False, True, True),
        ("planned", True, False, True, True),
        ("closed", True, False, True, True),
        ("live", True, True, False, False),
    ],
)
async def test_can_mark_done_follows_the_gate_of_the_text(
    monkeypatch: pytest.MonkeyPatch,
    status: str,
    keeper: bool,
    is_keeper: bool,
    can_write: bool,
    expected: bool,
) -> None:
    m = _meeting(status=status)
    m.protokollant_id = uuid4() if keeper else None

    async def _write(_self: Any, _meeting: Any, _principal: Any) -> bool:
        return can_write

    async def _is_keeper(_self: Any, _meeting: Any, _principal: Any) -> bool:
        return is_keeper

    monkeypatch.setattr(MeetingService, "can_write", _write)
    monkeypatch.setattr(MeetingService, "_is_protokollant", _is_keeper)
    svc = MeetingService(_QueueSession())  # type: ignore[arg-type]
    assert await svc.can_mark_done(m, _principal()) is expected


def test_meeting_patch_complete_needs_the_move() -> None:
    from pydantic import ValidationError

    from app.modules.livevote.schemas import MeetingPatch

    with pytest.raises(ValidationError):
        MeetingPatch.model_validate({"completeAgendaItemId": str(uuid4()), "status": "live"})
    patch = MeetingPatch.model_validate(
        {"completeAgendaItemId": str(uuid4()), "currentAgendaItemId": str(uuid4())}
    )
    assert patch.complete_agenda_item_id is not None


async def test_patch_next_item_marks_the_left_item_done(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.livevote.schemas import MeetingPatch

    m = _meeting(status="live")
    m.protokollant_id = uuid4()
    seen: list[dict[str, Any]] = []

    async def _done(_self: Any, meeting: Any, item_id: UUID, **kw: Any) -> None:
        seen.append({"meeting": meeting, "item": item_id, **kw})

    monkeypatch.setattr(AgendaService, "set_done_in_tx", _done)
    left, nxt = uuid4(), uuid4()
    svc = MeetingService(_QueueSession(executes=[res(m)], scalar_q=[m.id]))  # type: ignore[arg-type]
    await svc.patch(
        m.id,
        MeetingPatch(currentAgendaItemId=nxt, completeAgendaItemId=left),
        _keeper(monkeypatch),
    )
    assert m.current_agenda_item_id == nxt
    assert seen == [{"meeting": m, "item": left, "done": True, "actor": "keeper", "via": "next"}]


async def test_patch_next_item_without_the_done_gate_forbidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.livevote.schemas import MeetingPatch

    m = _meeting(status="live")

    async def _no(_self: Any, _meeting: Any, _principal: Any) -> bool:
        return False

    async def _done(*_a: Any, **_kw: Any) -> None:
        raise AssertionError("no done mark without the gate")

    monkeypatch.setattr(MeetingService, "can_mark_done", _no)
    monkeypatch.setattr(AgendaService, "set_done_in_tx", _done)
    svc = MeetingService(_QueueSession(executes=[res(m)], scalar_q=[m.id]))  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.patch(
            m.id,
            MeetingPatch(currentAgendaItemId=uuid4(), completeAgendaItemId=uuid4()),
            _keeper(monkeypatch),
        )


def test_set_agenda_done_forbidden(app: FastAPI, client: TestClient, fakes) -> None:
    fakes["meeting"]._meeting_out = _meeting_out(can_write=False)
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/agenda/{uuid4()}/done", json={"done": True})
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/problem+json")
    assert fakes["agenda"].calls == []


@pytest.mark.parametrize(
    ("status", "keeper", "is_keeper", "code"),
    [
        ("live", True, False, 403),
        ("live", True, True, 200),
        ("live", False, False, 200),
        ("planned", True, False, 200),
        ("closed", True, False, 200),
    ],
)
def test_set_agenda_done_live_only_the_protokollant(
    app: FastAPI,
    client: TestClient,
    fakes,
    status: str,
    keeper: bool,
    is_keeper: bool,
    code: int,
) -> None:
    out = _meeting_out(status=status, can_write=True, is_protokollant=is_keeper)
    fakes["meeting"]._meeting_out = out.model_copy(
        update={"protokollant_id": uuid4() if keeper else None}
    )
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/agenda/{uuid4()}/done", json={"done": False})
    assert r.status_code == code
    if code == 403:
        assert r.json()["code"] == "not_protokollant"
        assert fakes["agenda"].calls == []
        assert fakes["meeting"].agenda_pings == []
    else:
        assert fakes["agenda"].calls == ["set_done:False"]
        assert fakes["agenda"].actors == ["p"]
        assert fakes["meeting"].broadcasts == 0
        assert len(fakes["meeting"].agenda_pings) == 1


def test_set_agenda_done_needs_a_bool(app: FastAPI, client: TestClient, fakes) -> None:
    _login(app)
    r = client.put(f"/api/meetings/{uuid4()}/agenda/{uuid4()}/done", json={})
    assert r.status_code == 422


@pytest.mark.parametrize(
    ("perms", "can_manage", "final", "expected"),
    [
        (set(), True, False, True),
        (set(), True, True, False),
        ({"meeting.delete_finalized"}, True, True, True),
        ({"meeting.delete_finalized"}, False, True, False),
        (set(), False, False, False),
    ],
)
def test_can_delete_mirrors_the_delete_gate(
    perms: set[str], can_manage: bool, final: bool, expected: bool
) -> None:
    """Report `canDelete` like the delete route: a final protocol needs delete_finalized."""
    principal = Principal(sub="p", permissions=perms)
    assert MeetingService._can_delete(principal, can_manage=can_manage, final=final) is expected
