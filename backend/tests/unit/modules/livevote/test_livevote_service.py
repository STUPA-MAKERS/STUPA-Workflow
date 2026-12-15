"""MeetingService and BrokerPublisher.

The publisher tests cover the event translation and the security guard "no meeting, no
broadcast". A pure async vote must never leak into a live channel. The MeetingService
tests cover CRUD and control against a small fake session. The integration test covers
the database paths.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any
from uuid import uuid4

import pytest

from app.modules.livevote.schemas import MeetingCreate, MeetingOut, MeetingPatch
from app.modules.livevote.service import BrokerPublisher, MeetingService, meeting_channel
from app.modules.meetings.models import Meeting
from app.modules.voting.models import Vote
from app.modules.voting.schemas import TallyOut, VoteClosed, VoteOut
from app.shared.config_schemas import VoteConfig
from app.shared.errors import ConflictError, NotFoundError
from tests._support.principals import ROOT_TEAM_PERMISSIONS, patch_held


class _CaptureBroker:
    def __init__(self) -> None:
        self.messages: list[tuple[str, dict[str, object]]] = []

    async def publish(self, channel: str, message: dict[str, object]) -> None:
        self.messages.append((channel, message))

    def subscribe(self, channel: str):  # pragma: no cover - unused here
        raise NotImplementedError


def _vote_out(*, meeting_id, status: str = "open", secret: bool = False) -> VoteOut:
    config = VoteConfig.model_validate(
        {"options": ["yes", "no"], "majorityRule": "simple", "secret": secret}
    )
    return VoteOut(
        id=uuid4(),
        applicationId=uuid4(),
        meetingId=meeting_id,
        eligibleGroup="stupa",
        config=config,
        status=status,  # type: ignore[arg-type]
        secret=secret,
        tally=TallyOut(
            counts={"yes": 3, "no": 1},
            eligible=10,
            voted=4,
            present=8,
            revealed=status == "closed" or not secret,
            quorumMet=True,
            leading="yes",
        ),
    )


def test_meeting_channel() -> None:
    mid = uuid4()
    assert meeting_channel(mid) == f"meeting:{mid}"


@pytest.mark.asyncio
async def test_publisher_vote_opened_for_meeting_bound_vote() -> None:
    """Publish the open of a meeting-bound vote.

    A broadcast is a vote that opens now, not the replay of a connect.
    """
    broker = _CaptureBroker()
    mid = uuid4()
    vote = _vote_out(meeting_id=mid)
    await BrokerPublisher(broker).vote_opened(vote)
    [(channel, msg)] = broker.messages
    assert channel == f"meeting:{mid}"
    assert msg["type"] == "vote_opened"
    assert msg["options"] == ["yes", "no"]
    assert msg["replay"] is False


@pytest.mark.asyncio
async def test_publisher_skips_when_no_meeting() -> None:
    broker = _CaptureBroker()
    publisher = BrokerPublisher(broker)
    await publisher.vote_opened(_vote_out(meeting_id=None))
    await publisher.vote_tally(_vote_out(meeting_id=None))
    await publisher.vote_closed(
        VoteClosed(
            id=uuid4(),
            meetingId=None,
            result="passed",
            tally=TallyOut(counts={"yes": 1}, eligible=1, quorumMet=True),
        )
    )
    assert broker.messages == []


@pytest.mark.asyncio
async def test_publisher_vote_tally_and_closed() -> None:
    broker = _CaptureBroker()
    mid = uuid4()
    publisher = BrokerPublisher(broker)
    await publisher.vote_tally(_vote_out(meeting_id=mid))
    vid = uuid4()
    await publisher.vote_closed(
        VoteClosed(
            id=vid,
            meetingId=mid,
            result="rejected",
            tally=TallyOut(counts={"yes": 1, "no": 9}, eligible=10, quorumMet=True),
        )
    )
    tally_msg = broker.messages[0][1]
    closed_msg = broker.messages[1][1]
    assert tally_msg["type"] == "vote_tally"
    assert tally_msg["counts"] == {"yes": 3, "no": 1}
    assert closed_msg["type"] == "vote_closed"
    assert closed_msg["result"] == "rejected"
    assert closed_msg["voteId"] == str(vid)


@pytest.mark.asyncio
async def test_publisher_open_secret_vote_broadcasts_no_choice_counts() -> None:
    """Broadcast no choice counts for an open secret vote.

    The WebSocket and beamer fan-out of an open secret vote carries only the participation
    (3 + 1 of 10). It must never carry the choice counts or the leading option, so no
    interim result reaches the beamer or a phone.
    """
    broker = _CaptureBroker()
    mid = uuid4()
    await BrokerPublisher(broker).vote_tally(_vote_out(meeting_id=mid, secret=True))
    [(channel, msg)] = broker.messages
    assert channel == f"meeting:{mid}"
    assert msg["type"] == "vote_tally"
    assert msg["secret"] is True
    assert msg["counts"] == {}
    assert msg["leading"] is None
    assert msg["cast"] == 4
    assert msg["eligible"] == 10
    assert {3, 1}.isdisjoint(v for v in msg.values() if type(v) is int)


@pytest.mark.asyncio
async def test_publisher_closed_secret_vote_reveals_full_aggregates() -> None:
    """Reveal the full aggregates of a closed secret vote.

    The close reveals them through `vote_closed`, and a `vote_tally` with the closed status
    reveals them too. The counts appear only after the close.
    """
    broker = _CaptureBroker()
    mid = uuid4()
    await BrokerPublisher(broker).vote_tally(
        _vote_out(meeting_id=mid, status="closed", secret=True)
    )
    [(_, msg)] = broker.messages
    assert msg["counts"] == {"yes": 3, "no": 1}
    assert msg["leading"] == "yes"


@pytest.mark.asyncio
async def test_publisher_meeting_state() -> None:
    broker = _CaptureBroker()
    mid, aid = uuid4(), uuid4()
    out = MeetingOut(
        id=mid,
        gremiumId=uuid4(),
        title="GV",
        status="live",
        activeApplicationId=aid,
        createdAt=datetime(2026, 6, 8, tzinfo=UTC),
    )
    await BrokerPublisher(broker).meeting_state(out)
    [(channel, msg)] = broker.messages
    assert channel == f"meeting:{mid}"
    assert msg == {
        "type": "meeting_state",
        "activeApplicationId": str(aid),
        "currentAgendaItemId": None,
        "status": "live",
    }


@pytest.fixture(autouse=True)
def _no_audit_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the audit chain off the fake session, and find no open vote.

    `_FakeSession.execute` answers every query with the same row. The audit chain
    would read that row as the previous hash, and the open-vote check of the close
    would read it as an open vote.
    """
    import app.modules.livevote.service.lifecycle as lifecycle_mod

    async def _record(_session, **_kw):
        return None

    async def _no_open_vote(_self, _meeting_id):
        return None

    monkeypatch.setattr(lifecycle_mod, "audit_record", _record)
    monkeypatch.setattr(MeetingService, "open_vote", _no_open_vote)


class _Scalars:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return self._rows


class _Result:
    def __init__(self, value: object) -> None:
        self._value = value

    def scalar_one_or_none(self) -> object:
        return self._value

    def tuples(self) -> Any:
        return self

    def scalars(self) -> _Scalars:
        """Return an empty result, because `_votes_for` needs only `.scalars().all()`."""
        return _Scalars([])

    def all(self) -> list[object]:
        """Return no rows for the aggregate queries such as `_present_by_meeting`."""
        return []

    def first(self) -> None:
        """Return no row, because no election waits for the lot in these tests."""
        return None


class _FakeSession:
    def __init__(self, existing: object = None) -> None:
        self.existing = existing
        self.commits = 0
        self.added: list[object] = []

    async def execute(self, stmt: object) -> _Result:
        """Return no keeper period, because the meeting has none in these tests."""
        if "protocol_keeper_period" in str(stmt):
            return _Result(None)
        return _Result(self.existing)

    async def get(self, _model: object, _pk: object) -> object | None:
        """Return None, because the Gremium name lookup in `_emit` does not matter here."""
        return None

    async def scalar(self, _stmt: object) -> object | None:
        """Return None, because the meeting has no protocol in these tests."""
        return None

    def add(self, obj: object) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()  # type: ignore[attr-defined]
        self.added.append(obj)

    async def flush(self) -> None:
        """Set `created_at` on the insert like the database server default."""
        for obj in self.added:
            if getattr(obj, "created_at", None) is None:
                obj.created_at = datetime(2026, 6, 8, tzinfo=UTC)  # type: ignore[attr-defined]

    async def commit(self) -> None:
        self.commits += 1


@pytest.mark.asyncio
async def test_service_create_sets_planned_and_commits() -> None:
    """Create a meeting in status planned and commit.

    The create needs a date and a start time.
    """
    session = _FakeSession()
    svc = MeetingService(session)  # type: ignore[arg-type]
    gid = uuid4()
    out = await svc.create(
        MeetingCreate(gremiumId=gid, title="GV", date=date(2026, 6, 20), startTime=time(18, 0)),
        _principal(),
    )
    assert out.status == "planned"
    assert out.gremium_id == gid
    assert session.commits == 1


@pytest.mark.asyncio
async def test_meeting_create_requires_date_and_time() -> None:
    """`MeetingCreate` is invalid without a date and a time."""
    import pydantic

    with pytest.raises(pydantic.ValidationError):
        MeetingCreate(gremiumId=uuid4(), title="GV")  # type: ignore[call-arg]


@pytest.mark.asyncio
async def test_service_get_not_found() -> None:
    svc = MeetingService(_FakeSession(existing=None))  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        await svc.get(uuid4(), _principal())


@pytest.mark.asyncio
async def test_service_patch_applies_and_broadcasts_meeting_state() -> None:
    """Apply a patch and broadcast the meeting state.

    The start needs a protocol writer; without one the service answers 409.
    """
    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()
    meeting.status = "planned"
    meeting.date = None
    meeting.active_application_id = None
    meeting.protokollant_id = uuid4()
    meeting.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    session = _FakeSession(existing=meeting)
    broker = _CaptureBroker()
    svc = MeetingService(session, BrokerPublisher(broker))  # type: ignore[arg-type]

    aid = uuid4()
    out = await svc.patch(
        meeting.id, MeetingPatch(status="live", activeApplicationId=aid), _principal()
    )
    assert out.status == "live"
    assert out.active_application_id == aid
    assert session.commits == 1
    [(channel, msg)] = broker.messages
    assert channel == f"meeting:{meeting.id}"
    assert msg["status"] == "live"


@pytest.mark.asyncio
async def test_service_patch_to_live_without_protokollant_conflicts() -> None:
    """Planned to live without a protocol writer returns 409 and keeps the status."""
    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()
    meeting.status = "planned"
    meeting.date = None
    meeting.active_application_id = None
    meeting.protokollant_id = None
    meeting.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(meeting.id, MeetingPatch(status="live"), _principal())
    assert meeting.status == "planned"


@pytest.mark.asyncio
async def test_service_patch_without_publisher_is_silent() -> None:
    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()
    meeting.status = "live"
    meeting.date = None
    meeting.active_application_id = None
    meeting.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    out = await svc.patch(meeting.id, MeetingPatch(status="closed"), _principal())
    assert out.status == "closed"


@pytest.mark.asyncio
async def test_service_patch_closed_session_cannot_reopen() -> None:
    """The closed status is terminal and rejects a reopen to live or to planned."""
    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()
    meeting.status = "closed"
    meeting.date = None
    meeting.active_application_id = None
    meeting.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    for target in ("live", "planned"):
        with pytest.raises(ConflictError):
            await svc.patch(meeting.id, MeetingPatch(status=target), _principal())
    assert meeting.status == "closed"


@pytest.mark.asyncio
async def test_service_open_vote_returns_row() -> None:
    """Return the open vote row.

    The autouse fixture stubs `open_vote` on the facade, so the test calls the real one.
    """
    vote = Vote(application_id=uuid4(), eligible_group="stupa", config={})
    svc = MeetingService(_FakeSession(existing=vote))  # type: ignore[arg-type]
    from app.modules.livevote.service.votes import VoteReadOps

    assert await VoteReadOps.open_vote(svc, uuid4()) is vote


class _ListResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def tuples(self) -> Any:
        return self

    def scalars(self) -> _ListResult:
        return self

    def all(self) -> list[Any]:
        return self._rows

    def scalar_one_or_none(self) -> object:
        return self._rows[0] if self._rows else None


class _ListSession:
    """Return the rows queued for each `execute` call, in FIFO order."""

    def __init__(self, *result_sets: list[Any]) -> None:
        self._queue = list(result_sets)

    async def execute(self, _stmt: object) -> _ListResult:
        return _ListResult(self._queue.pop(0) if self._queue else [])

    async def scalar(self, _stmt: object) -> None:
        """No account and no root team: the holder query finds nothing."""
        return None


def _meeting_row(*, status: str = "planned") -> Meeting:
    m = Meeting(gremium_id=uuid4(), title="GV")
    m.id = uuid4()
    m.status = status
    m.date = None
    m.active_application_id = None
    m.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    return m


@pytest.mark.asyncio
async def test_service_list_maps_protocol_and_keeps_order() -> None:
    """Map the protocol ids and keep the order of the list.

    Only the first meeting has a protocol.
    """
    m1, m2 = _meeting_row(), _meeting_row()
    pid = uuid4()
    session = _ListSession([m1, m2], [(m1.id, pid, "draft")])
    out = await MeetingService(session).list(_principal())  # type: ignore[arg-type]
    assert [o.id for o in out] == [m1.id, m2.id]
    assert out[0].protocol_id == pid
    assert out[1].protocol_id is None


@pytest.mark.asyncio
async def test_service_list_with_gremium_filter() -> None:
    m = _meeting_row()
    out = await MeetingService(_ListSession([m], [])).list(_principal(), m.gremium_id)  # type: ignore[arg-type]
    assert [o.id for o in out] == [m.id]


@pytest.mark.asyncio
async def test_service_list_empty_returns_empty() -> None:
    out = await MeetingService(_ListSession([])).list(_principal())  # type: ignore[arg-type]
    assert out == []


def _principal():
    """Build a principal.

    For an admin the permission flags short-circuit without a gremium query against the fake
    session.
    """
    from app.modules.auth.principal import Principal

    return Principal(sub="mgr", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))


def test_meeting_patch_requires_at_least_one_field() -> None:
    import pytest as _pytest
    from pydantic import ValidationError

    with _pytest.raises(ValidationError):
        MeetingPatch()


def _meeting(status: str = "planned") -> Meeting:
    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()
    meeting.status = status
    meeting.date = None
    meeting.closed_at = None
    meeting.active_application_id = None
    meeting.created_at = datetime(2026, 6, 8, tzinfo=UTC)
    return meeting


@pytest.mark.asyncio
async def test_service_patch_close_sets_closed_at() -> None:
    """A change to closed stamps `closed_at` once, for the end of the protocol.

    A second close is a no-op and does not overwrite the stamp.
    """
    meeting = _meeting(status="live")
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    out = await svc.patch(meeting.id, MeetingPatch(status="closed"), _principal())
    assert out.status == "closed"
    assert meeting.closed_at is not None
    first = meeting.closed_at
    await svc.patch(meeting.id, MeetingPatch(status="closed"), _principal())
    assert meeting.closed_at == first


@pytest.mark.asyncio
async def test_service_patch_protokollant_locked_after_finalize(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A final protocol locks the protocol writer and returns 409."""
    meeting = _meeting()

    async def _final(self, _mid):
        return True

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        await svc.patch(meeting.id, MeetingPatch(protokollantId=uuid4()), _principal())


class _DeletableSession(_FakeSession):
    def __init__(self, existing: object = None) -> None:
        super().__init__(existing)
        self.deleted: list[object] = []

    async def delete(self, obj: object) -> None:
        self.deleted.append(obj)


def _audit_capture(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    import app.modules.livevote.service.lifecycle as livevote_lifecycle_mod

    calls: list[dict[str, Any]] = []

    async def _record(session, **kw):
        calls.append(kw)

    monkeypatch.setattr(livevote_lifecycle_mod, "audit_record", _record)
    return calls


@pytest.mark.asyncio
async def test_service_delete_finalized_requires_special_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only `meeting.delete_finalized` deletes a meeting with a final protocol.

    Without the permission the service returns 403 and deletes nothing.

    The manager holds `session.manage` through a gremium role of the meeting.
    """
    from app.modules.auth.principal import Principal
    from app.shared.errors import ForbiddenError

    meeting = _meeting(status="closed")

    async def _final(self, _mid):
        return True

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    calls = _audit_capture(monkeypatch)
    session = _DeletableSession(existing=meeting)
    svc = MeetingService(session)  # type: ignore[arg-type]

    from app.modules.gremien import gremium_roles as gremium_roles_mod

    async def _manages(_s, _sub, perm, _now=None):
        return {meeting.gremium_id} if perm == "session.manage" else set()

    monkeypatch.setattr(gremium_roles_mod, "gremium_ids_with_permission", _manages)

    patch_held(monkeypatch, _manages)
    manager = Principal(sub="mgr")
    with pytest.raises(ForbiddenError):
        await svc.delete(meeting.id, manager)
    assert session.deleted == []
    assert calls == []

    privileged = Principal(sub="archiv", permissions={"meeting.delete_finalized"})
    await svc.delete(meeting.id, privileged)
    assert session.deleted == [meeting]
    assert calls[0]["action"].value == "meeting_delete"
    assert calls[0]["data"]["finalizedProtocol"] is True


@pytest.mark.asyncio
async def test_service_delete_unfinalized_is_audited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A normal delete also goes into the audit log with finalizedProtocol=False."""
    meeting = _meeting()

    async def _final(self, _mid):
        return False

    monkeypatch.setattr(MeetingService, "_protocol_final", _final)
    calls = _audit_capture(monkeypatch)
    session = _DeletableSession(existing=meeting)
    svc = MeetingService(session)  # type: ignore[arg-type]
    await svc.delete(meeting.id, _principal())
    assert session.deleted == [meeting]
    assert calls[0]["data"]["finalizedProtocol"] is False
    assert calls[0]["target_id"] == str(meeting.id)


@pytest.mark.asyncio
async def test_service_patch_closed_session_keeps_its_protocol_writer() -> None:
    """(spec 000982): the protocol writer closes with the meeting."""
    meeting = _meeting(status="closed")
    svc = MeetingService(_FakeSession(existing=meeting))  # type: ignore[arg-type]
    with pytest.raises(ConflictError) as ei:
        await svc.patch(meeting.id, MeetingPatch(protokollantId=uuid4()), _principal())
    assert ei.value.code == "meeting_closed"


async def test_pool_substitute_sees_committee_timeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A member of the substitute pool sees the meeting timeline of its Gremien.

    The visible set is the union of the member Gremien and the pool Gremien. The user
    needs no own membership.

    The pool helper returns the pool Gremium.
    """
    from app.modules.auth.principal import Principal
    from app.modules.meetings import rules as livevote_permissions_mod
    from tests._support.auth_fakes import fake_session

    member_g = uuid4()
    pool_g = uuid4()

    async def _members(_session, _sub, now=None):
        return {member_g}

    async def _pool(_session, _sub):
        return {pool_g}

    monkeypatch.setattr(livevote_permissions_mod, "gremium_member_ids", _members)
    monkeypatch.setattr(livevote_permissions_mod, "substitute_gremien_for_sub", _pool)
    svc = MeetingService(fake_session())
    visible = await svc._visible_gremium_ids(Principal(sub="sub-1", permissions=set()))
    assert visible == {member_g, pool_g}


async def test_pool_substitute_not_live_participant_without_delegation() -> None:
    """Pool membership gives only the timeline view, never the live channel.

    The live channel needs a concrete delegation. `is_participant` checks it.

    `is_member` finds no membership, and `_delegated_meeting_ids` returns none.
    """
    from app.modules.auth.principal import Principal
    from tests._support.auth_fakes import fake_session, result

    gremium = uuid4()
    meeting = uuid4()
    svc = MeetingService(fake_session(result(), result()))
    is_part = await svc.is_participant(meeting, gremium, Principal(sub="sub-1", permissions=set()))
    assert is_part is False


async def test_assert_can_read_denies_non_member(monkeypatch: pytest.MonkeyPatch) -> None:
    """A foreign logged-in user must not read meeting details.

    Meeting details include the roster. The user is not a member, not in the pool, not
    a manager and not the receiver of a delegation.

    `_get` returns the meeting. The pool query and the delegated query stay empty.
    """
    from app.modules.auth.principal import Principal
    from app.modules.meetings import rules as mod
    from app.shared.errors import ForbiddenError
    from tests._support.auth_fakes import fake_session, result

    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(mod, "gremium_member_ids", _none)
    svc = MeetingService(fake_session(result(meeting), result(), result()))
    with pytest.raises(ForbiddenError):
        await svc.assert_can_read(meeting.id, Principal(sub="x", permissions=set()))


async def test_assert_can_read_allows_member(monkeypatch: pytest.MonkeyPatch) -> None:
    """A member of the meeting Gremium can read.

    The fake session answers `_get` and the pool query.
    """
    from app.modules.auth.principal import Principal
    from app.modules.meetings import rules as mod
    from tests._support.auth_fakes import fake_session, result

    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()

    async def _member(_s, _sub, now=None):
        return {meeting.gremium_id}

    monkeypatch.setattr(mod, "gremium_member_ids", _member)
    svc = MeetingService(fake_session(result(meeting), result()))
    await svc.assert_can_read(meeting.id, Principal(sub="x", permissions=set()))


async def test_view_all_sees_every_committee() -> None:
    """The global read holder sees every Gremium.

    `_visible_gremium_ids` returns `None`, which means no Gremium filter. The admin
    role behaves the same way.

    The short circuit needs no database query.
    """
    from app.modules.auth.principal import Principal
    from tests._support.auth_fakes import fake_session

    svc = MeetingService(fake_session())
    visible = await svc._visible_gremium_ids(Principal(sub="viewer", permissions={"meeting.view"}))
    assert visible is None


async def test_view_all_is_live_participant_without_membership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The live read channel opens across every Gremium.

    The holder needs no membership and no delegation. The channel stays read only. A
    separate gate still controls the right to vote.

    `meeting.view` short-circuits before any query.
    """
    from app.modules.auth.principal import Principal
    from app.modules.meetings import rules as mod
    from tests._support.auth_fakes import fake_session

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(mod, "gremium_member_ids", _none)
    svc = MeetingService(fake_session())
    is_part = await svc.is_participant(
        uuid4(), uuid4(), Principal(sub="viewer", permissions={"meeting.view"})
    )
    assert is_part is True


async def test_view_all_can_read_foreign_meeting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`assert_can_read` opens a foreign meeting to the read holder.

    The holder is neither a member nor a delegate of that Gremium and gets no 403.

    `_get` returns the meeting. `meeting.view` short-circuits `_visible`, so no pool
    query runs.
    """
    from app.modules.auth.principal import Principal
    from app.modules.meetings import rules as mod
    from tests._support.auth_fakes import fake_session, result

    meeting = Meeting(gremium_id=uuid4(), title="GV")
    meeting.id = uuid4()

    async def _none(_s, _sub, now=None):
        return set()

    monkeypatch.setattr(mod, "gremium_member_ids", _none)
    svc = MeetingService(fake_session(result(meeting)))
    await svc.assert_can_read(meeting.id, Principal(sub="viewer", permissions={"meeting.view"}))
