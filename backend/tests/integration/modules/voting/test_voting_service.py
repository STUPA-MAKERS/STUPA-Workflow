"""Integration test for the voting service.

The test uses a real Postgres from testcontainers and a real schema.

`UNIQUE(vote,voter)` of `voted_marker` turns a double vote into a 409 `already_voted`:
a ballot never changes after the cast. A cast writes `voted_marker` and `secret_ballot`
without a link to the identity. The percent quorum comes from the
eligible snapshot. `close` computes the `result` and fires the result branch in the
same transaction.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.admin.service.forms import FormVersionWriter
from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import Application
from app.modules.applications.schemas import ApplicationCreate
from app.modules.applications.service import ApplicationsService
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.auth.rbac import vote_group_key
from app.modules.flow.dispatch import DispatchedAction
from app.modules.flow.models import FlowVersion, State, Transition
from app.modules.forms.schemas import FormVersionCreate
from app.modules.gremien.models import Gremium, GremiumMembership, GremiumRole
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.modules.voting.schemas import VoteCreate
from app.modules.voting.service import VotingService
from app.shared.config_schemas import FormFieldDef, VoteConfig
from app.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationProblem,
)
from tests._support.principals import ROOT_TEAM_PERMISSIONS

pytestmark = pytest.mark.integration

NOW = datetime(2026, 6, 6, 12, 0, tzinfo=UTC)


class _Recorder:
    def __init__(self) -> None:
        self.actions: list[DispatchedAction] = []

    async def dispatch(self, actions: Sequence[DispatchedAction]) -> None:
        self.actions.extend(actions)


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _seed(session: AsyncSession) -> tuple[Application, dict[str, State]]:
    """Create an application type, a form, a flow and an application in `voting`.

    The vote result moves the flow from `voting` to `approved`, `rejected` or `review`.

    The vote state has two fixed exits, pass and fail, and the close fires one of them.
    A passed vote takes pass to approved. A rejected vote or a tie takes fail to
    rejected, which is fail-closed. The application is confirmed, because an unconfirmed
    one rests in the flow.
    """
    gremium = Gremium(name="G", slug=f"g-{uuid.uuid4()}")
    session.add(gremium)
    await session.flush()
    app_type = ApplicationType(
        gremium_id=gremium.id, key=f"t-{uuid.uuid4()}", name_i18n={}, has_budget=False
    )
    session.add(app_type)
    await session.commit()

    forms = FormVersionWriter(session)
    await forms.create_form_version(
        app_type.id,
        FormVersionCreate(
            fields=[FormFieldDef(key="title", type="text", label={"de": "Titel"}, required=True)],
            activate=True,
        ),
        "tester",
    )

    flow = FlowVersion(version=1, active=True, editor_layout={})
    session.add(flow)
    await session.flush()
    states = {
        "voting": State(
            flow_version_id=flow.id,
            key="voting",
            label_i18n={},
            edit_allowed=False,
            is_initial=True,
        ),
        "approved": State(
            flow_version_id=flow.id, key="approved", label_i18n={}, edit_allowed=False
        ),
        "rejected": State(
            flow_version_id=flow.id, key="rejected", label_i18n={}, edit_allowed=False
        ),
        "review": State(flow_version_id=flow.id, key="review", label_i18n={}, edit_allowed=True),
    }
    session.add_all(list(states.values()))
    await session.flush()
    session.add_all(
        [
            Transition(
                flow_version_id=flow.id,
                from_state_id=states["voting"].id,
                to_state_id=states["approved"].id,
                label_i18n={},
                branch="pass",
                actions=[],
                order=0,
            ),
            Transition(
                flow_version_id=flow.id,
                from_state_id=states["voting"].id,
                to_state_id=states["rejected"].id,
                label_i18n={},
                branch="fail",
                actions=[],
                order=1,
            ),
        ]
    )
    await session.commit()

    apps = ApplicationsService(session)
    app, _ = await apps.create(
        ApplicationCreate.model_validate(
            {"typeId": str(app_type.id), "data": {"title": "T"}, "applicantEmail": "a@example.org"}
        )
    )
    app_row = await session.get(Application, app.id)
    assert app_row is not None
    app_row.current_state_id = states["voting"].id
    app_row.email_confirmed_at = datetime.now(UTC)
    await session.commit()
    return app_row, states


def _config(**over: object) -> dict[str, Any]:
    base: dict[str, Any] = {
        "options": ["yes", "no", "abstain"],
        "majorityRule": "simple",
        "secret": True,
    }
    base.update(over)
    return VoteConfig.model_validate(base).model_dump(by_alias=True)


async def _make_vote(
    session: AsyncSession,
    app: Application,
    *,
    eligible_count: int | None = None,
    **cfg: object,
) -> Vote:
    """Create a vote for the gremium of the application as its eligible group."""
    vote = Vote(
        application_id=app.id,
        eligible_group=str(app.gremium_id),
        config=_config(**cfg),
        eligible_count=eligible_count,
        status="draft",
    )
    session.add(vote)
    await session.commit()
    return vote


def _voter(sub: str, vote: Vote) -> Principal:
    """A voter with the gremium `vote.cast` in the gremium of ``vote``."""
    return Principal(sub=sub, groups={vote_group_key(vote.eligible_group)})


async def test_double_vote_conflict_409(session: AsyncSession) -> None:
    """A second ballot gives 409, and the first ballot stays as it was."""
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    svc = VotingService(session)
    await svc.open(vote.id, now=NOW)

    assert (await svc.cast(vote.id, _voter("v1", vote), "yes", now=NOW)).status == "cast"
    with pytest.raises(ConflictError) as ei:
        await svc.cast(vote.id, _voter("v1", vote), "no", now=NOW)
    assert ei.value.code == "already_voted"
    rows = (
        (await session.execute(select(SecretBallot.choice).where(SecretBallot.vote_id == vote.id)))
        .scalars()
        .all()
    )
    assert rows == ["yes"]


async def test_not_in_group_forbidden(session: AsyncSession) -> None:
    """A raw OIDC claim and the gremium key of another gremium both miss the roster."""
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    svc = VotingService(session)
    await svc.open(vote.id, now=NOW)
    outsider = Principal(sub="x", groups={vote.eligible_group, vote_group_key(uuid.uuid4())})
    with pytest.raises(ForbiddenError):
        await svc.cast(vote.id, outsider, "yes", now=NOW)


async def test_secret_vote_unlinks_choice_from_voter(session: AsyncSession) -> None:
    """A vote keeps who voted apart from what they chose.

    The markers name the voters, and the secret ballots hold the choices without an
    identity. A double vote gives 409.
    """
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    svc = VotingService(session)
    await svc.open(vote.id, now=NOW)

    await svc.cast(vote.id, _voter("v1", vote), "yes", now=NOW)
    await svc.cast(vote.id, _voter("v2", vote), "no", now=NOW)
    with pytest.raises(ConflictError) as ei:
        await svc.cast(vote.id, _voter("v1", vote), "no", now=NOW)
    assert ei.value.code == "already_voted"

    markers = (
        (await session.execute(select(VotedMarker.voter_sub).where(VotedMarker.vote_id == vote.id)))
        .scalars()
        .all()
    )
    secrets = (
        (await session.execute(select(SecretBallot.choice).where(SecretBallot.vote_id == vote.id)))
        .scalars()
        .all()
    )
    assert sorted(markers) == ["v1", "v2"]
    assert sorted(secrets) == ["no", "yes"]


def test_secret_ballot_has_no_timestamp_column() -> None:
    """No `at` column on a secret ballot, so no sub-and-time correlation channel."""
    assert "at" not in SecretBallot.__table__.columns
    assert set(SecretBallot.__table__.columns.keys()) == {"id", "vote_id", "choice"}


async def test_percent_quorum_denominator_is_roster_not_voters(
    session: AsyncSession,
) -> None:
    """The percent quorum divides by the roster, not by the voters.

    The Gremium holds 20 members with a voting right, independent of who logs in or
    votes. The open counts them again (spec 000939), so the count of the
    create does not matter. 5 votes give 5/20 = 25%, below 50%, so the quorum is missed.
    A denominator of the voters alone would give 5/5 = 100% and fail open. A missed
    quorum blocks the close with 409 instead of a silent rejected. The way out is
    to collect more votes or to cancel the vote.
    """
    app, _ = await _seed(session)
    assert app.gremium_id is not None
    for _n in range(20):
        await _add_member(session, app.gremium_id, ["vote.cast"])
    vote = await _make_vote(session, app, eligible_count=3, quorum={"type": "percent", "value": 50})
    svc = VotingService(session)
    await svc.open(vote.id, now=NOW)
    for i in range(5):
        await svc.cast(vote.id, _voter(f"v{i}", vote), "yes", now=NOW)

    pre = await svc.get(vote.id)
    assert pre.tally.eligible == 20
    assert pre.tally.quorum_met is False

    closer = Principal(sub="mgr")
    with pytest.raises(ConflictError):
        await svc.close(vote.id, closer)


@pytest.mark.parametrize(
    ("choices", "tie_break", "result", "target"),
    [
        (["yes", "yes", "no"], "rejected", "passed", "approved"),
        (["no", "no", "yes"], "rejected", "rejected", "rejected"),
        (["yes", "no"], "tie", "tie", "rejected"),
    ],
)
async def test_close_branches_to_flow(
    session: AsyncSession, choices: list[str], tie_break: str, result: str, target: str
) -> None:
    app, states = await _seed(session)
    vote = await _make_vote(session, app, tieBreak=tie_break)
    rec = _Recorder()
    svc = VotingService(session, rec)
    await svc.open(vote.id, now=NOW)
    for i, ch in enumerate(choices):
        await svc.cast(vote.id, _voter(f"v{i}", vote), ch, now=NOW)

    closer = Principal(sub="mgr")
    out = await svc.close(vote.id, closer)
    assert out.result == result
    assert out.new_state_id == states[target].id

    refreshed = await session.get(Application, app.id)
    assert refreshed is not None
    await session.refresh(refreshed)
    assert refreshed.current_state_id == states[target].id

    vote_row = await session.get(Vote, vote.id)
    assert vote_row is not None
    await session.refresh(vote_row)
    assert vote_row.status == "closed"
    assert vote_row.result == result


async def test_concurrent_cast_same_voter_exactly_one_wins(
    migrated: tuple[str, str], session: AsyncSession
) -> None:
    """Let exactly one of two parallel casts by the same voter win.

    The two `cast` calls run over separate sessions. Exactly one ballot persists. The
    other call fails with a 409. The database UNIQUE constraint raises it, not the
    application logic.
    """
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    await VotingService(session).open(vote.id, now=NOW)

    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    try:

        async def _cast(choice: str) -> object:
            async with maker() as s:
                try:
                    return await VotingService(s).cast(vote.id, _voter("v1", vote), choice, now=NOW)
                except ConflictError as exc:
                    return exc

        first, second = await asyncio.gather(_cast("yes"), _cast("no"))
    finally:
        await eng.dispose()

    conflicts = [r for r in (first, second) if isinstance(r, ConflictError)]
    accepted = [r for r in (first, second) if not isinstance(r, ConflictError)]
    assert len(conflicts) == 1
    assert len(accepted) == 1
    for model in (VotedMarker, SecretBallot):
        count = (
            await session.execute(
                select(func.count()).select_from(model).where(model.vote_id == vote.id)
            )
        ).scalar_one()
        assert count == 1


async def _gremium_member_with_vote_manage(
    session: AsyncSession, gremium_id: uuid.UUID
) -> Principal:
    """Build a principal that holds `vote.manage` through a Gremium role, not globally.

    The principal has no groups and no global permission. The Gremium role alone grants
    the right.
    """
    row = PrincipalRow(sub=f"gm-{uuid.uuid4()}", display_name="GM", email="gm@x.de")
    session.add(row)
    await session.flush()
    role = GremiumRole(
        gremium_id=gremium_id,
        key=f"r-{uuid.uuid4()}",
        name_i18n={"de": "VS"},
        permissions=["vote.manage"],
    )
    session.add(role)
    await session.flush()
    session.add(
        GremiumMembership(principal_id=row.id, gremium_id=gremium_id, gremium_role_id=role.id)
    )
    await session.commit()
    return Principal(sub=row.sub, permissions=set())


async def test_assert_can_manage_admin_passes_global_keys_do_not(
    session: AsyncSession,
) -> None:
    """An admin passes for any Gremium.

    A stale global `vote.manage` or `vote.cast` grants nothing.
    """
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    svc = VotingService(session)
    vote_row = await session.get(Vote, vote.id)
    assert vote_row is not None
    await svc.assert_can_manage(
        vote_row, Principal(sub="adm", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    )
    for perm in ("vote.manage", "vote.cast"):
        with pytest.raises(ForbiddenError):
            await svc.assert_can_manage(vote_row, Principal(sub="c", permissions={perm}))


async def test_assert_can_manage_per_gremium_role(session: AsyncSession) -> None:
    """Let a per-Gremium `vote.manage` holder manage a vote of the own Gremium.

    The holder still may not manage a vote of another Gremium.

    The `eligible_group` of the vote holds the Gremium UUID as text. The same holder may
    not manage a vote of another Gremium, so cross-tenant access is fail-closed.
    """
    app, _ = await _seed(session)
    type_row = await session.get(ApplicationType, app.type_id)
    assert type_row is not None and type_row.gremium_id is not None
    gremium_id = type_row.gremium_id
    vote = Vote(
        application_id=app.id,
        eligible_group=str(gremium_id),
        config=_config(),
        status="draft",
    )
    session.add(vote)
    await session.commit()

    holder = await _gremium_member_with_vote_manage(session, gremium_id)
    vote_row = await session.get(Vote, vote.id)
    assert vote_row is not None
    await VotingService(session).assert_can_manage(vote_row, holder)

    other = Gremium(name="Other", slug=f"o-{uuid.uuid4()}")
    session.add(other)
    await session.flush()
    foreign_vote = Vote(
        application_id=None,
        eligible_group=str(other.id),
        config=_config(),
        status="draft",
    )
    session.add(foreign_vote)
    await session.commit()
    foreign_row = await session.get(Vote, foreign_vote.id)
    assert foreign_row is not None
    with pytest.raises(ForbiddenError):
        await VotingService(session).assert_can_manage(foreign_row, holder)


async def test_close_then_get_reports_result(session: AsyncSession) -> None:
    app, _ = await _seed(session)
    vote = await _make_vote(session, app)
    svc = VotingService(session)
    await svc.open(vote.id, now=NOW)
    await svc.cast(vote.id, _voter("v1", vote), "yes", now=NOW)
    await svc.close(vote.id, Principal(sub="mgr"))

    out = await svc.get(vote.id)
    assert out.status == "closed"
    assert out.result == "passed"
    assert out.tally.result == "passed"
    assert out.tally.counts["yes"] == 1


async def _add_member(session: AsyncSession, gremium_id: uuid.UUID, permissions: list[str]) -> None:
    row = PrincipalRow(sub=f"m-{uuid.uuid4()}", display_name="M", email="m@x.de")
    session.add(row)
    await session.flush()
    role = GremiumRole(
        gremium_id=gremium_id,
        key=f"r-{uuid.uuid4()}",
        name_i18n={"de": "R"},
        permissions=permissions,
    )
    session.add(role)
    await session.flush()
    session.add(
        GremiumMembership(principal_id=row.id, gremium_id=gremium_id, gremium_role_id=role.id)
    )
    await session.commit()


async def test_create_hides_an_unconfirmed_application(session: AsyncSession) -> None:
    """An unconfirmed guest application rests in the flow: a vote on it gives 404."""
    app, _ = await _seed(session)
    assert app.gremium_id is not None
    gremium_id = app.gremium_id
    app.email_confirmed_at = None
    await session.commit()
    body = VoteCreate.model_validate(
        {"config": _config(secret=True), "eligibleGroup": str(gremium_id)}
    )
    with pytest.raises(NotFoundError):
        await VotingService(session).create(app.id, body, Principal(sub="m"))
    assert (
        await session.scalar(
            select(func.count()).select_from(Vote).where(Vote.application_id == app.id)
        )
    ) == 0


async def test_create_counts_the_roster_and_binds_the_gremium(
    session: AsyncSession,
) -> None:
    """The eligible count and the gremium check against the real schema.

    The server stores the number of members with `vote.cast` as `eligible_count`. A
    vote of another gremium than the one of the application gives 422.
    """
    app, _ = await _seed(session)
    assert app.gremium_id is not None
    gremium_id = app.gremium_id
    await _add_member(session, gremium_id, ["vote.cast"])
    await _add_member(session, gremium_id, ["vote.cast", "session.manage"])
    await _add_member(session, gremium_id, ["protocol.write"])
    svc = VotingService(session)
    body = VoteCreate.model_validate(
        {
            "config": _config(secret=True, quorum={"type": "percent", "value": 50}),
            "eligibleGroup": str(gremium_id),
        }
    )
    manager = Principal(sub="m")
    out = await svc.create(app.id, body, manager)
    stored = await session.get(Vote, out.id)
    assert stored is not None
    assert stored.eligible_count == 2
    assert stored.eligible_group == str(gremium_id)

    other = Gremium(name="Other", slug=f"o-{uuid.uuid4()}")
    session.add(other)
    await session.commit()
    with pytest.raises(ValidationProblem) as err:
        await svc.create(
            app.id,
            VoteCreate.model_validate(
                {"config": _config(secret=True), "eligibleGroup": str(other.id)}
            ),
            manager,
        )
    assert err.value.code == "eligible_group_mismatch"
    with pytest.raises(ValidationProblem) as err:
        await svc.create(
            app.id,
            VoteCreate.model_validate(
                {"config": _config(secret=True), "eligibleGroup": str(uuid.uuid4())}
            ),
            manager,
        )
    assert err.value.code == "eligible_group_invalid"
