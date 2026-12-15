"""Integration test for live voting against real Postgres and Redis.

The tests run against real infrastructure.

* MeetingService CRUD and meeting control. The schema keeps the FK
  ``vote.meeting_id → meeting.id``.
* **Cast race**: parallel casts of the same voter pass the lock and a DB ``UNIQUE``
  constraint. Exactly **one** ballot survives.
* **Redis pub/sub fan-out** over **two** broker instances, which are two app instances
  on one Redis. A publish on A reaches the subscriber of B. See the acceptance
  criterion "fan-out over 2 instances".
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import date as _date
from datetime import time as _time

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import Application
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.flow.models import FlowVersion
from app.modules.forms.models import FormVersion
from app.modules.gremien.models import Gremium, GremiumMembership, GremiumRole
from app.modules.livevote.broker import RedisBroker
from app.modules.livevote.locks import RedisLocker
from app.modules.livevote.schemas import MeetingCreate, MeetingPatch
from app.modules.livevote.service import BrokerPublisher, MeetingService, meeting_channel
from app.modules.meetings.agenda_service import AgendaService
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.modules.voting.service import VotingService
from app.shared.config_schemas import VoteConfig
from app.shared.errors import BadRequestError, ConflictError
from tests._support.principals import ROOT_TEAM_PERMISSIONS

pytestmark = pytest.mark.integration

_CONFIG = VoteConfig.model_validate(
    {"options": ["yes", "no"], "majorityRule": "simple", "secret": True}
)


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _gremium_and_application(session: AsyncSession) -> tuple[Gremium, Application]:
    gremium = Gremium(name="G", slug=f"g-{uuid.uuid4()}")
    session.add(gremium)
    await session.flush()
    app_type = ApplicationType(
        gremium_id=gremium.id, key=f"t-{uuid.uuid4()}", name_i18n={}, has_budget=False
    )
    session.add(app_type)
    await session.flush()
    form_version = FormVersion(application_type_id=app_type.id, version=1)
    flow_version = FlowVersion(version=1)
    session.add_all([form_version, flow_version])
    await session.flush()
    application = Application(
        type_id=app_type.id,
        form_version_id=form_version.id,
        flow_version_id=flow_version.id,
    )
    session.add(application)
    await session.commit()
    return gremium, application


async def _member(session: AsyncSession, gremium: Gremium) -> PrincipalRow:
    """Create an active Gremium member as a candidate protocol writer.

    The member holds `protocol.write`, so the member can keep the minutes.
    """
    p = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="Max P", email="m@x.de")
    session.add(p)
    await session.flush()
    role = GremiumRole(
        gremium_id=gremium.id,
        key=f"r-{uuid.uuid4()}",
        name_i18n={"de": "M"},
        permissions=["protocol.write"],
    )
    session.add(role)
    await session.flush()
    session.add(
        GremiumMembership(
            principal_id=p.id,
            gremium_id=gremium.id,
            gremium_role_id=role.id,
        )
    )
    await session.flush()
    return p


async def test_meeting_crud_and_patch(session: AsyncSession) -> None:
    """Create, read and patch a meeting.

    An admin may control the meeting; any other user needs a board membership. The create
    needs a date and a start time. A start without a protocol writer gives 409, because the
    protocol needs one.
    """
    gremium, _ = await _gremium_and_application(session)
    member = await _member(session, gremium)
    await session.commit()
    svc = MeetingService(session)
    principal = Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    created = await svc.create(
        MeetingCreate(
            gremiumId=gremium.id,
            title="GV",
            date=_date(2026, 6, 20),
            startTime=_time(18, 0),
        ),
        principal,
    )
    assert created.status == "planned"

    fetched = await svc.get(created.id, principal)
    assert fetched.title == "GV"

    with pytest.raises(ConflictError):
        await svc.patch(created.id, MeetingPatch(status="live"), principal)

    await svc.patch(
        created.id,
        MeetingPatch.model_validate({"protokollantId": str(member.id)}),
        principal,
    )
    patched = await svc.patch(created.id, MeetingPatch(status="live"), principal)
    assert patched.status == "live"
    assert patched.can_control is True


async def test_list_timeline_keyset_pagination(session: AsyncSession) -> None:
    """Timeline keyset: past goes backward, upcoming forward, undated last.

    The meetings are inserted directly, because `MeetingCreate` needs a date and a start
    time and this test needs an undated meeting for the end of the sort order. Today is in
    2026, so 2020 and 2021 are past and 2030 and 2031 upcoming. Upcoming runs earliest first
    with the undated meeting last, and the cursor pages through the list. Past runs most
    recent first, going backward; undated and upcoming meetings stay out.
    """
    gremium, _ = await _gremium_and_application(session)
    svc = MeetingService(session)
    principal = Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))

    async def mk(title: str, day: _date | None = None) -> None:
        session.add(Meeting(gremium_id=gremium.id, title=title, date=day, status="planned"))
        await session.commit()

    await mk("past-2020", _date(2020, 1, 1))
    await mk("past-2021", _date(2021, 6, 15))
    await mk("fut-2030", _date(2030, 1, 1))
    await mk("fut-2031", _date(2031, 1, 1))
    await mk("undated")

    up: list[str] = []
    cursor: str | None = None
    while True:
        page = await svc.list_timeline(
            principal, direction="upcoming", cursor=cursor, limit=2, gremium_id=gremium.id
        )
        up.extend(m.title for m in page.items)
        cursor = page.next_cursor
        if cursor is None:
            break
    assert up == ["fut-2030", "fut-2031", "undated"]

    past: list[str] = []
    cursor = None
    while True:
        page = await svc.list_timeline(
            principal, direction="past", cursor=cursor, limit=1, gremium_id=gremium.id
        )
        past.extend(m.title for m in page.items)
        cursor = page.next_cursor
        if cursor is None:
            break
    assert past == ["past-2021", "past-2020"]


async def test_list_timeline_rejects_bad_cursor(session: AsyncSession) -> None:
    svc = MeetingService(session)
    principal = Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    with pytest.raises(BadRequestError):
        await svc.list_timeline(principal, direction="past", cursor="!!not-base64!!")


async def test_list_filter_gremien_visibility(session: AsyncSession) -> None:
    """List only the Gremien that have at least ONE visible meeting.

    `/meetings/committees` hides a Gremium of the member that has no
    meeting. It also hides a Gremium with a meeting where the principal is NOT a member.
    An admin sees every Gremium that has any meeting.

    The member belongs to `g_with`, which has a meeting, and not to `g_other`. `g_empty` has
    no meeting. Both `g_empty` and `g_other` drop out. An admin sees every Gremium with a
    meeting, and never a Gremium without one.

    The same member also joins `g_empty`, which has no meeting, and `g_empty` must not show
    up.
    """
    svc = MeetingService(session)
    g_with = Gremium(name="Mit Sitzung", slug=f"g-{uuid.uuid4()}")
    g_empty = Gremium(name="Ohne Sitzung", slug=f"g-{uuid.uuid4()}")
    g_other = Gremium(name="Fremd", slug=f"g-{uuid.uuid4()}")
    session.add_all([g_with, g_empty, g_other])
    await session.flush()

    member = await _member(session, g_with)
    role2 = GremiumRole(gremium_id=g_empty.id, key=f"r-{uuid.uuid4()}", name_i18n={"de": "M"})
    session.add(role2)
    await session.flush()
    session.add(
        GremiumMembership(
            principal_id=member.id,
            gremium_id=g_empty.id,
            gremium_role_id=role2.id,
        )
    )
    session.add(Meeting(gremium_id=g_with.id, title="A", date=_date(2026, 7, 1), status="planned"))
    session.add(Meeting(gremium_id=g_other.id, title="B", date=_date(2026, 7, 2), status="planned"))
    await session.commit()

    member_principal = Principal(sub=member.sub, roles=[])
    seen = await svc.list_filter_gremien(member_principal)
    assert [g.name for g in seen] == ["Mit Sitzung"]

    admin_gremien = await svc.list_filter_gremien(
        Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    )
    admin_seen = {g.name for g in admin_gremien}
    assert {"Mit Sitzung", "Fremd"} <= admin_seen
    assert "Ohne Sitzung" not in admin_seen


async def test_open_vote_lookup(session: AsyncSession) -> None:
    gremium, application = await _gremium_and_application(session)
    meeting = Meeting(gremium_id=gremium.id, title="GV", status="live")
    session.add(meeting)
    await session.flush()
    vote = Vote(
        application_id=application.id,
        meeting_id=meeting.id,
        eligible_group=str(gremium.id),
        config=_CONFIG.model_dump(by_alias=True),
        eligible_count=5,
        status="open",
    )
    session.add(vote)
    await session.commit()

    found = await MeetingService(session).open_vote(meeting.id)
    assert found is not None and found.id == vote.id


async def test_parallel_casts_yield_single_ballot(
    session: AsyncSession, migrated: tuple[str, str]
) -> None:
    """Race: many parallel casts of the same voter give exactly one ballot.

    A voter needs the gremium `vote.cast` in the Gremium of the vote, because `service.cast`
    fails closed. The right is the namespaced key `vote:<gremium>`, which only a real
    `vote.cast` membership sets; the bare UUID string does not work.
    """
    gremium, application = await _gremium_and_application(session)
    meeting = Meeting(gremium_id=gremium.id, title="GV", status="live")
    session.add(meeting)
    await session.flush()
    vote = Vote(
        application_id=application.id,
        meeting_id=meeting.id,
        eligible_group=str(gremium.id),
        config=_CONFIG.model_dump(by_alias=True),
        eligible_count=5,
        status="open",
    )
    session.add(vote)
    await session.commit()

    from app.modules.auth.rbac import vote_group_key

    principal = Principal(sub="alice", groups={vote_group_key(gremium.id)})
    from datetime import UTC, datetime

    now = datetime.now(UTC)

    async def _cast() -> str:
        eng = create_async_engine(migrated[1])
        maker = async_sessionmaker(eng, expire_on_commit=False)
        try:
            async with maker() as s:
                try:
                    await VotingService(s).cast(vote.id, principal, "yes", now=now)
                    return "ok"
                except ConflictError:
                    return "conflict"
        finally:
            await eng.dispose()

    results = await asyncio.gather(*[_cast() for _ in range(8)])
    assert results.count("ok") == 1
    assert results.count("conflict") == 7

    for model in (VotedMarker, SecretBallot):
        count = (
            await session.execute(
                select(func.count()).select_from(model).where(model.vote_id == vote.id)
            )
        ).scalar_one()
        assert count == 1


async def test_redis_pubsub_fanout_two_instances(redis_url: str) -> None:
    """Two brokers (two app instances) on one Redis: a publish on A reaches B.

    The test lets the subscription settle before the publish.
    """
    import redis.asyncio as aioredis

    client_a = aioredis.from_url(redis_url)
    client_b = aioredis.from_url(redis_url)
    await client_a.flushdb()
    instance_a = RedisBroker(client_a)
    instance_b = RedisBroker(client_b)
    mid = uuid.uuid4()
    channel = meeting_channel(mid)

    try:
        async with instance_b.subscribe(channel) as sub_b:

            async def _first() -> dict[str, object]:
                async for msg in sub_b:
                    return msg
                raise AssertionError("no message")  # pragma: no cover

            reader = asyncio.create_task(_first())
            await asyncio.sleep(0.1)
            await instance_a.publish(channel, {"type": "vote_tally", "counts": {"yes": 1}})
            received = await asyncio.wait_for(reader, timeout=5)
        assert received == {"type": "vote_tally", "counts": {"yes": 1}}
    finally:
        await client_a.aclose()
        await client_b.aclose()


async def test_redis_lock_blocks_concurrent_holder(redis_url: str) -> None:
    """Refuse a second holder while the first holder keeps the Redis lock.

    The lock is free again after the release.
    """
    import redis.asyncio as aioredis

    client = aioredis.from_url(redis_url)
    await client.flushdb()
    try:
        locker = RedisLocker(client)
        async with locker.acquire("vote:x:cast:bob") as first:
            assert first is True
            async with locker.acquire("vote:x:cast:bob") as second:
                assert second is False
        async with locker.acquire("vote:x:cast:bob") as again:
            assert again is True
    finally:
        await client.aclose()


async def test_broker_publisher_roundtrip_over_redis(redis_url: str) -> None:
    """BrokerPublisher to RedisBroker: the aggregated vote_tally lands on the channel."""
    import redis.asyncio as aioredis

    from app.modules.voting.schemas import TallyOut, VoteOut

    client = aioredis.from_url(redis_url)
    await client.flushdb()
    mid, vid = uuid.uuid4(), uuid.uuid4()
    broker = RedisBroker(client)
    vote_out = VoteOut(
        id=vid,
        applicationId=uuid.uuid4(),
        meetingId=mid,
        eligibleGroup="stupa",
        config=_CONFIG,
        status="open",
        secret=True,
        tally=TallyOut(counts={"yes": 2, "no": 0}, eligible=5, quorumMet=False),
    )
    try:
        async with broker.subscribe(meeting_channel(mid)) as sub:

            async def _first() -> dict[str, object]:
                async for msg in sub:
                    return msg
                raise AssertionError("no message")  # pragma: no cover

            reader = asyncio.create_task(_first())
            await asyncio.sleep(0.1)
            await BrokerPublisher(broker).vote_tally(vote_out)
            msg = await asyncio.wait_for(reader, timeout=5)
        assert msg["type"] == "vote_tally"
        assert msg["counts"] == {"yes": 2, "no": 0}
        assert "voter" not in msg
    finally:
        await client.aclose()


async def test_agenda_set_body_renames_tops(session: AsyncSession) -> None:
    """``set_body(title=...)`` renames free-text and application agenda items.

    The body needs a live meeting; the rename alone also passes when planned. An application
    item shows its own title after a rename and keeps the application title in
    `applicationTitle`. A rename back to the application title removes the own title. With
    `body=None` the existing body stays, but the rename still happens.
    """
    gremium, application = await _gremium_and_application(session)
    application.data = {"title": "Antrag X"}
    meeting = Meeting(gremium_id=gremium.id, title="GV", status="live")
    session.add(meeting)
    await session.flush()
    free = MeetingAgendaItem(
        meeting_id=meeting.id, application_id=None, title="Freitext", position=0
    )
    backed = MeetingAgendaItem(meeting_id=meeting.id, application_id=application.id, position=1)
    session.add_all([free, backed])
    await session.commit()

    svc = AgendaService(session)

    items = await svc.set_body(meeting.id, free.id, body="hello", title="Neuer Titel")
    by_id = {i.id: i for i in items}
    assert by_id[free.id].title == "Neuer Titel"
    assert by_id[free.id].body == "hello"

    items = await svc.set_body(meeting.id, backed.id, body="x", title="Eigener Titel")
    by_id = {i.id: i for i in items}
    assert by_id[backed.id].title == "Eigener Titel"
    assert by_id[backed.id].application_title == "Antrag X"

    items = await svc.set_body(meeting.id, backed.id, title="Antrag X")
    by_id = {i.id: i for i in items}
    assert by_id[backed.id].title == "Antrag X"
    refreshed = await session.get(MeetingAgendaItem, backed.id)
    assert refreshed is not None and refreshed.title is None

    items = await svc.set_body(meeting.id, free.id, title="Wieder anders")
    by_id = {i.id: i for i in items}
    assert by_id[free.id].title == "Wieder anders"
    assert by_id[free.id].body == "hello"


async def test_list_timeline_fuzzy_search(session: AsyncSession) -> None:
    """Fuzzy search against real Postgres: pg_trgm collapses the timeline.

    An active query merges past and upcoming into ONE list sorted by relevance with
    offset paging. The test hits the real trigram path. A typo still matches. Meetings
    out of scope and other Gremien drop out. The match comes first.

    An admin sees every Gremium. The typo "Haushaltsitzung" with one s still gives a trigram
    match in one list. The search joins the Gremium name and therefore finds all three
    meetings.
    """
    gremium = Gremium(name="Studierendenparlament", slug=f"g-{uuid.uuid4()}")
    session.add(gremium)
    await session.commit()
    svc = MeetingService(session)
    principal = Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    for title, day in (
        ("Haushaltssitzung", _date(2026, 6, 20)),
        ("Wahlausschuss", _date(2026, 1, 10)),
        ("Klausurtagung", _date(2026, 9, 5)),
    ):
        await svc.create(
            MeetingCreate(gremiumId=gremium.id, title=title, date=day, startTime=_time(18, 0)),
            principal,
        )

    page = await svc.list_timeline(principal, direction="upcoming", q="Haushaltsitzung", limit=20)
    assert page.next_cursor is None
    assert [m.title for m in page.items] == ["Haushaltssitzung"]

    by_gremium = await svc.list_timeline(
        principal, direction="upcoming", q="Studierendenparlament", limit=20
    )
    assert {m.title for m in by_gremium.items} == {
        "Haushaltssitzung",
        "Wahlausschuss",
        "Klausurtagung",
    }

    empty = await svc.list_timeline(principal, direction="upcoming", q="zzzzznope", limit=20)
    assert empty.items == [] and empty.next_cursor is None
