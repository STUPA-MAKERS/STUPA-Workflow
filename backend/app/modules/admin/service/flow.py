"""Global flow versioning: read the active graph, save new immutable versions.

Exactly one global flow exists for all application types.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select, update

from app.modules.admin.schemas import FlowVersionCreate, FlowVersionOut
from app.modules.admin.service.service_base import ConfigServiceBase
from app.modules.audit.actions import AuditAction
from app.modules.config_revision.service import (
    ENTITY_FLOW,
    GLOBAL_ID,
    ConfigRevisionService,
)
from app.modules.flow.models import FlowVersion, State, Transition
from app.modules.site_config.feature_uses import flow_uses, uses_of
from app.modules.site_config.features import ALL_FEATURES, active_features
from app.modules.teams import holders
from app.shared.config_schemas import (
    FlowGraph,
    FlowValidationError,
    StateDef,
    validate_flow_graph,
)
from app.shared.errors import ValidationProblem
from app.shared.guards import budget_ids_of_action, guard_role_refs


def _parse_uuid(ref: str) -> UUID | None:
    """Return the UUID that ``ref`` spells, or ``None`` when it is no UUID."""
    try:
        return UUID(ref)
    except ValueError:
        return None


class FlowOps(ConfigServiceBase):
    """Read the active global flow graph and save new immutable versions."""

    async def get_active_global_flow(self) -> FlowGraph | None:
        """Read the graph of the active global flow.

        Returns:
            The graph of the active version. ``None`` when no global flow
            exists yet. The editor then starts with an empty graph.
        """
        version = await self.session.scalar(
            select(FlowVersion).where(FlowVersion.active.is_(True)).limit(1)
        )
        if version is None:
            return None
        states = (
            await self.session.scalars(select(State).where(State.flow_version_id == version.id))
        ).all()
        transitions = (
            await self.session.scalars(
                select(Transition)
                .where(Transition.flow_version_id == version.id)
                .order_by(Transition.order)
            )
        ).all()
        key_by_id = {s.id: s.key for s in states}
        return FlowGraph.model_validate(
            {
                "states": [
                    {
                        "key": s.key,
                        "label": s.label_i18n,
                        "color": s.color,
                        "editAllowed": s.edit_allowed,
                        "isInitial": s.is_initial,
                        "isTerminal": s.is_terminal,
                        "isApproved": s.is_approved,
                        "isDenied": s.is_denied,
                        "kind": s.kind,
                        "config": s.config or {},
                    }
                    for s in states
                ],
                "transitions": [
                    {
                        "from": key_by_id[t.from_state_id],
                        "to": key_by_id[t.to_state_id],
                        "label": t.label_i18n or None,
                        "color": t.color,
                        "guard": t.guard,
                        "actions": t.actions or [],
                        "order": t.order,
                        "automatic": t.automatic,
                        "branch": t.branch,
                        "requiresAction": t.requires_action,
                        "offerOnOrderStatus": t.offer_on_order_status,
                    }
                    for t in transitions
                ],
                "layout": version.editor_layout or None,
            }
        )

    async def _check_features(self, graph: FlowGraph) -> None:
        """Refuse a graph that uses a feature that is off.

        An Antrag must not reach a state that waits for a vote or a meeting that nobody
        can open.

        Raises:
            ValidationProblem: A state or a transition needs a feature that is off.
                ``errors`` names each one.
        """
        off = ALL_FEATURES - await active_features(self.session)
        blocked = uses_of(flow_uses(graph), off)
        if blocked:
            raise ValidationProblem(
                "The flow uses a feature that is switched off.",
                errors=[use.as_error() for use in blocked],
            )

    async def create_global_flow_version(
        self,
        payload: FlowVersionCreate,
        actor: str,
        *,
        action: AuditAction = AuditAction.CONFIG_ACTIVATION,
        extra_data: dict[str, Any] | None = None,
    ) -> FlowVersionOut:
        """Save the global flow as a new, immutable version.

        Every save creates a new ``flow_version`` with fresh ``state`` and
        ``transition`` rows. Earlier versions stay untouched, together with
        their rows and their ``status_event`` references. A version is never
        deleted.

        Applications are not pinned to a version. The save moves ALL of them to
        the newest version by state KEY. A removed key falls back to the
        initial state. The graph must have exactly one initial state
        (``validate_flow_graph``).

        The save also writes a ``config_revision`` snapshot of the graph plus a
        linked audit entry. ``action`` and ``extra_data`` support the restore
        and revert path.

        The active version is deactivated BEFORE the add, because the partial
        unique index ``uq_flow_version_one_active_global`` allows one active row and
        ``session.execute`` flushes pending inserts. The remap sets ``updated_at`` to
        its old value, because a flow edit does not change the application and
        ``onupdate=func.now()`` would set the activation time.

        Raises:
            ValidationProblem: The graph is invalid, or it uses a feature that is off.
        """
        from app.modules.applications.models import Application

        try:
            validate_flow_graph(payload.graph)
        except FlowValidationError as exc:
            raise ValidationProblem(
                "Invalid flow graph.", errors=[{"field": "graph", "msg": str(exc)}]
            ) from exc
        await self._check_features(payload.graph)
        await self._check_budget_refs(payload.graph)
        await self._check_role_refs(payload.graph)

        app_rows = (
            await self.session.execute(
                select(Application.id, State.key).join(
                    State, State.id == Application.current_state_id
                )
            )
        ).all()
        app_keys: dict[UUID, str] = dict(app_rows)

        max_version = await self.session.scalar(
            select(FlowVersion.version).order_by(FlowVersion.version.desc()).limit(1)
        )
        await self.session.execute(
            update(FlowVersion).where(FlowVersion.active.is_(True)).values(active=False)
        )
        version = FlowVersion(
            version=(max_version or 0) + 1,
            active=True,
            editor_layout=payload.graph.layout or {},
        )
        self.session.add(version)
        await self.session.flush()

        added = [
            (state, await self._add_state(version.id, state)) for state in payload.graph.states
        ]
        id_by_key = {state.key: row.id for state, row in added}
        state_by_key = {state.key: row for state, row in added}
        initial_id = next((row.id for state, row in reversed(added) if state.is_initial), None)

        for order, trans in enumerate(payload.graph.transitions):
            self.session.add(
                Transition(
                    flow_version_id=version.id,
                    from_state_id=id_by_key[trans.from_],
                    to_state_id=id_by_key[trans.to],
                    label_i18n=trans.label or {},
                    color=trans.color,
                    guard=trans.guard,
                    actions=trans.actions,
                    order=trans.order if trans.order is not None else order,
                    automatic=trans.automatic,
                    branch=trans.branch,
                    requires_action=trans.requires_action,
                    offer_on_order_status=trans.offer_on_order_status,
                )
            )

        for app_id, key in app_keys.items():
            await self.session.execute(
                update(Application)
                .where(Application.id == app_id)
                .values(
                    current_state_id=id_by_key.get(key, initial_id),
                    flow_version_id=version.id,
                    updated_at=Application.updated_at,
                )
            )
        await self.session.execute(
            update(Application)
            .where(Application.current_state_id.is_(None))
            .values(
                current_state_id=initial_id,
                flow_version_id=version.id,
                updated_at=Application.updated_at,
            )
        )
        await self._move_vote_team(list(state_by_key.values()))

        await ConfigRevisionService(self.session).record(
            entity_type=ENTITY_FLOW,
            entity_id=GLOBAL_ID,
            snapshot=payload.graph.model_dump(by_alias=True),
            actor=actor,
            action=action,
            extra_data={**(extra_data or {}), "global": True},
        )
        await self.session.commit()
        return FlowVersionOut(
            id=version.id,
            version=version.version,
            active=True,
        )

    async def _add_state(self, version_id: UUID, state: StateDef) -> State:
        """Insert the row of one state of the new version and flush it, for its id."""
        row = State(
            flow_version_id=version_id,
            key=state.key,
            label_i18n=state.label,
            color=state.color,
            edit_allowed=state.edit_allowed,
            is_initial=state.is_initial,
            is_terminal=state.is_terminal,
            is_approved=state.is_approved,
            is_denied=state.is_denied,
            kind=state.kind,
            config=state.config,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def _check_role_refs(self, graph: FlowGraph) -> None:
        """Refuse a graph whose guard names a role that does not exist (spec 003707).

        `roleIs` and `applicantRoleIs` take the id of a role of any team or the key of a
        role of the root team. A reference to no role would make a guard that is never
        true, without a sign.

        Raises:
            ValidationProblem: A guard names no role (422 ``role_unknown``).
        """
        refs = sorted({ref for t in graph.transitions for ref in guard_role_refs(t.guard)})
        unknown = [ref for ref in refs if not await holders.role_ids_by_ref(self.session, ref)]
        if unknown:
            raise ValidationProblem(
                "A guard of the flow names a role that does not exist.",
                code="role_unknown",
                errors=[{"field": "graph", "msg": f"unknown role {ref!r}"} for ref in unknown],
            )

    async def _check_budget_refs(self, graph: FlowGraph) -> None:
        """Refuse a graph whose cost-center actions name an unknown cost center.

        `assignBudgetFromMap` names a cost center per field value, and
        `assignBudgetFromApplicantTeam` may name the root of its search. Both must
        exist, or the action could never assign anything.

        Raises:
            ValidationProblem: A referenced budget id is no UUID or does not exist (422).
        """
        from app.modules.budget.tree_models import Budget

        refs = {
            ref for t in graph.transitions for a in t.actions for ref in budget_ids_of_action(a)
        }
        if not refs:
            return
        parsed = {ref: _parse_uuid(ref) for ref in refs}
        ids = {i for i in parsed.values() if i is not None}
        found = (
            set((await self.session.scalars(select(Budget.id).where(Budget.id.in_(ids)))).all())
            if ids
            else set()
        )
        bad = {ref for ref, i in parsed.items() if i is None} | {str(i) for i in ids - found}
        if bad:
            raise ValidationProblem(
                "Invalid flow graph.",
                errors=[
                    {"field": "graph", "msg": f"unknown cost center id {ref!r} in an action"}
                    for ref in sorted(bad)
                ],
            )

    async def _move_vote_team(self, states: list[State]) -> None:
        """Re-derive the vote Team snapshot of the moved applications.

        Every application now sits in a state of the new version. The snapshot
        follows that state:

        * a non-vote state clears it,
        * a vote state with a fixed `teamId` sets that Team (as the old code,
          which read the state config, did after an edit of the Team),
        * a vote state with `teamSource: "budget"` keeps a snapshot that exists.
          The vote runs on, and the snapshot stays what the application got on entry.
          An application without a snapshot gets the effective deciding Team of
          its cost center, or none. Such an application stays in the state; nobody
          but an admin can then vote on it, and a person moves it on by hand.

        The rows keep `updated_at`, like the state remap.
        """
        from app.modules.applications.models import Application
        from app.modules.flow.vote_team import resolve_vote_team, team_from_budget

        vote_states = [s for s in states if s.kind == "vote"]
        set_ones = update(Application).where(Application.vote_team_id.is_not(None))
        clear = (
            set_ones.where(Application.current_state_id.not_in([s.id for s in vote_states]))
            if vote_states
            else set_ones
        )
        await self.session.execute(
            clear.values(vote_team_id=None, updated_at=Application.updated_at)
        )
        for state in vote_states:
            if not team_from_budget(state):
                await self.session.execute(
                    update(Application)
                    .where(Application.current_state_id == state.id)
                    .values(
                        vote_team_id=await resolve_vote_team(self.session, state, None),
                        updated_at=Application.updated_at,
                    )
                )
                continue
            rows = (
                await self.session.execute(
                    select(Application.id, Application.budget_id).where(
                        Application.current_state_id == state.id,
                        Application.vote_team_id.is_(None),
                    )
                )
            ).all()
            for app_id, budget_id in rows:
                team = await resolve_vote_team(self.session, state, budget_id)
                if team is not None:
                    await self.session.execute(
                        update(Application)
                        .where(Application.id == app_id)
                        .values(vote_team_id=team, updated_at=Application.updated_at)
                    )
