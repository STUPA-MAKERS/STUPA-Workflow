"""The deciding Team of a vote state (flow variant B).

A `vote` state names its Team in one of two ways:

* `config.teamId: "<uuid>"`: a fixed Team, or
* `config.teamsource: "budget"`: the effective deciding Team of the cost center
  of the application (`budget.decision_team_id`, own or inherited).

When an application enters a vote state, the engine stores the resolved Team in
`application.vote_team_id` (the snapshot). When it leaves the vote state, the engine
clears the column. Every reader of "the Team of the vote" reads the snapshot, not
the state config.

Fail closed: a state with `teamsource: "budget"` whose Team does not resolve
must not take the application. `NO_VOTE_TEAM` is the problem code of that refusal.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application
from app.modules.budget.decision import effective_decision_team
from app.modules.flow.models import State
from app.modules.teams.models import Team, TeamMeetingSettings
from app.shared.errors import ConflictError
from app.shared.guards import TEAM_SOURCE_BUDGET

NO_VOTE_TEAM = "no_vote_team"


def _config(state: State) -> dict[str, Any]:
    return state.config if isinstance(state.config, dict) else {}


def team_from_budget(state: State | None) -> bool:
    """Tell whether `state` is a vote state that takes its Team from the cost center."""
    return (
        state is not None
        and state.kind == "vote"
        and _config(state).get("teamsource") == TEAM_SOURCE_BUDGET
    )


def fixed_team_ref(state: State) -> UUID | None:
    """Return the fixed `config.teamId` of a state as a UUID, or `None`."""
    ref = _config(state).get("teamId")
    if not isinstance(ref, str) or not ref:
        return None
    try:
        return UUID(ref)
    except ValueError:
        return None


async def resolve_vote_team(
    session: AsyncSession, state: State | None, budget_id: UUID | None
) -> UUID | None:
    """Resolve the Team that a state gives an application with cost center `budget_id`.

    A non-vote state gives `None`. A fixed `teamId` counts only when the Team
    exists, so the foreign key of the snapshot always holds.
    """
    if state is None or state.kind != "vote":
        return None
    if team_from_budget(state):
        return await effective_decision_team(session, budget_id)
    ref = fixed_team_ref(state)
    if ref is None:
        return None
    return await session.scalar(
        select(Team.id)
        .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
        .where(Team.id == ref)
    )


def no_vote_team_error() -> ConflictError:
    """Build the 409 of a refused entry into a vote state without a Team."""
    return ConflictError(
        "The cost center has no deciding Team. Assign a cost center with a deciding Team first.",
        code=NO_VOTE_TEAM,
    )


async def snapshot_for_entry(
    session: AsyncSession, state: State | None, budget_id: UUID | None
) -> UUID | None:
    """Resolve the snapshot for an entry into `state`, and fail closed.

    Raises:
        ConflictError: `no_vote_team` (409) when `state` takes its Team from the
            cost center and none resolves.
    """
    team = await resolve_vote_team(session, state, budget_id)
    if team is None and team_from_budget(state):
        raise no_vote_team_error()
    return team


async def in_budget_vote_state(session: AsyncSession, app: Application) -> bool:
    """Tell whether the cost center of the application is locked by its vote.

    The lock holds while the application sits in a vote state whose Team comes from
    the cost center and a snapshot exists: a change would contradict the snapshot of
    the deciding Team. Without a snapshot (its Team went away) the cost center
    stays open, so a person can repair the application; `fill_snapshot` then takes
    the Team of the new cost center.
    """
    if app.current_state_id is None or app.vote_team_id is None:
        return False
    return team_from_budget(await session.get(State, app.current_state_id))


async def fill_snapshot(session: AsyncSession, app: Application) -> None:
    """Take the snapshot from the new cost center of an application without one.

    The call follows a cost-center change in the same transaction. It changes
    nothing outside a vote state with `teamsource: "budget"`, and nothing when a
    snapshot exists.
    """
    if app.current_state_id is None or app.vote_team_id is not None:
        return
    if team_from_budget(await session.get(State, app.current_state_id)):
        app.vote_team_id = await effective_decision_team(session, app.budget_id)
