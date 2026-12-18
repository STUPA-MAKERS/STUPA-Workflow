"""Flow variant B at the flow save (real Postgres).

* The save refuses an `assignBudgetFromMap` or `assignBudgetFromApplicantTeam`
  action that names an unknown cost center (422).
* The activation re-derives the snapshot `vote_team_id` of the moved applications:
  a non-vote state clears it, a fixed vote state sets its Team, a vote state with
  `teamSource: "budget"` keeps an existing snapshot and fills a missing one from the
  cost center.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.admin.schemas import FlowVersionCreate
from app.modules.admin.service import ConfigService
from app.modules.applications.models import Application
from app.modules.budget.tree_models import Budget
from app.modules.flow.models import State
from app.modules.forms.models import FormVersion
from app.shared.errors import ValidationProblem
from tests._support.teams_db import add_meeting_team
from tests.integration.modules.admin.test_admin_service import _make_type

pytestmark = pytest.mark.integration

_ACTOR = "oidc|admin"


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


def _graph(
    vote_config: dict[str, Any], actions: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {
        "states": [
            {"key": "review", "label": {"de": "P"}, "isInitial": True},
            {"key": "gvote", "label": {"de": "GV"}, "kind": "vote", "config": vote_config},
            {
                "key": "fixed",
                "label": {"de": "FV"},
                "kind": "vote",
                "config": vote_config if "teamId" in vote_config else {},
            },
            {"key": "done", "label": {"de": "OK"}},
        ],
        "transitions": [
            {"from": "review", "to": "gvote", "actions": actions or []},
            {"from": "review", "to": "fixed"},
            {"from": "gvote", "to": "done", "branch": "pass"},
            {"from": "gvote", "to": "done", "branch": "fail"},
            {"from": "fixed", "to": "done", "branch": "pass"},
            {"from": "fixed", "to": "done", "branch": "fail"},
        ],
    }


async def _save(session: AsyncSession, graph: dict[str, Any]) -> uuid.UUID:
    out = await ConfigService(session).create_global_flow_version(
        FlowVersionCreate.model_validate({"graph": graph}), _ACTOR
    )
    return out.id


async def _state(session: AsyncSession, version: uuid.UUID, key: str) -> uuid.UUID:
    return (
        await session.scalars(
            select(State.id).where(State.flow_version_id == version, State.key == key)
        )
    ).one()


async def _snapshot(session: AsyncSession, app_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Application.vote_team_id)
        .where(Application.id == app_id)
        .execution_options(populate_existing=True)
    )


async def test_save_refuses_unknown_cost_centers(session: AsyncSession) -> None:
    """Refuse unknown cost centers on save; known ones raise nothing."""
    g = await add_meeting_team(session, name="G")
    await session.commit()
    fixed = {"teamId": str(g.id)}
    for action in (
        {"type": "assignBudgetFromMap", "field": "f", "map": {"a": str(uuid.uuid4())}},
        {"type": "assignBudgetFromMap", "field": "f", "map": {"a": "not-a-uuid"}},
        {"type": "assignBudgetFromApplicantTeam", "parentId": str(uuid.uuid4())},
    ):
        graph = _graph(fixed)
        graph["transitions"].append({"from": "review", "to": "done", "actions": [action]})
        with pytest.raises(ValidationProblem):
            await _save(session, graph)
    key = f"K{uuid.uuid4().hex[:8]}"
    top = Budget(parent_id=None, key=key, path_key=key, name="T")
    session.add(top)
    await session.commit()
    graph = _graph(fixed)
    graph["transitions"].append(
        {
            "from": "review",
            "to": "done",
            "actions": [
                {"type": "assignBudgetFromMap", "field": "f", "map": {"a": str(top.id)}},
                {"type": "assignBudgetFromApplicantTeam", "parentId": str(top.id)},
            ],
        }
    )
    await _save(session, graph)


async def test_activation_rederives_the_snapshot(session: AsyncSession) -> None:
    """Derive the snapshot again on activation.

    In v2, `gvote` takes the cost center and `fixed` moves to Team A.
    """
    tag = uuid.uuid4().hex[:8]
    g_a, g_b, g_old = [await add_meeting_team(session, name=n) for n in ("a", "b", "old")]
    await session.flush()
    budget = Budget(
        parent_id=None, key=f"K{tag}", path_key=f"K{tag}", name="T", decision_team_id=g_b.id
    )
    session.add(budget)
    await session.commit()

    v1 = await _save(session, _graph({"teamId": str(g_old.id)}))
    app_type = await _make_type(session)
    fv = FormVersion(application_type_id=app_type.id, version=1)
    session.add(fv)
    await session.flush()

    def _app(
        state: uuid.UUID, snapshot: uuid.UUID | None, budget_id: uuid.UUID | None
    ) -> Application:
        return Application(
            type_id=app_type.id,
            form_version_id=fv.id,
            flow_version_id=v1,
            current_state_id=state,
            data={},
            vote_team_id=snapshot,
            budget_id=budget_id,
        )

    keep = _app(await _state(session, v1, "gvote"), g_old.id, budget.id)
    fill = _app(await _state(session, v1, "gvote"), None, budget.id)
    empty = _app(await _state(session, v1, "gvote"), None, None)
    fixed = _app(await _state(session, v1, "fixed"), g_old.id, None)
    review = _app(await _state(session, v1, "review"), g_old.id, None)
    session.add_all([keep, fill, empty, fixed, review])
    await session.commit()

    graph = _graph({"teamSource": "budget"})
    graph["states"][2]["config"] = {"teamId": str(g_a.id)}
    await _save(session, graph)

    assert await _snapshot(session, keep.id) == g_old.id
    assert await _snapshot(session, fill.id) == g_b.id
    assert await _snapshot(session, empty.id) is None
    assert await _snapshot(session, fixed.id) == g_a.id
    assert await _snapshot(session, review.id) is None


async def test_save_refuses_a_guard_with_an_unknown_role(session: AsyncSession) -> None:
    """(spec 003707): `roleIs` names a role of the root team by key, or a role by id."""
    team_id = str((await add_meeting_team(session, name="G")).id)
    await session.commit()
    for guard, known in (
        ({"roleIs": "no-such-role"}, False),
        ({"and": [{"applicantRoleIs": str(uuid.uuid4())}]}, False),
        ({"roleIs": "admin"}, True),
    ):
        graph = _graph({"teamId": team_id})
        graph["transitions"].append({"from": "review", "to": "done", "guard": guard})
        if known:
            await _save(session, graph)
            continue
        with pytest.raises(ValidationProblem) as refused:
            await _save(session, graph)
        assert refused.value.code == "role_unknown"
        await session.rollback()
