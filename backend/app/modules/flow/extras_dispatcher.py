"""Flow action handlers for the agenda and the cost-center actions.

`addToNextSession` appends the application as an agenda item to the earliest meeting of
the given Gremium that is still `planned` and whose date is today or later in local time.
Without a `gremiumId` the handler takes the Gremium of the vote
(`application.vote_gremium_id`, set by the engine before the commit). A live or closed
meeting never gets the item. If no such meeting exists, the handler logs the case and
skips the action. `assignBudget` attaches a cost center. It derives the current fiscal
year of the top-level node: the single active open year, or of several the one that
contains today. `assignBudgetFromField` does the
same with the cost center id that a form field holds. `assignBudgetFromApplicantGremium`
takes the single cost center whose own deciding Gremium is a Gremium of the applicant.
`assignBudgetFromMap` maps the value of a form field to a cost center. No cost-center
action assigns a cost center to an application of a type without money (`has_budget`
false, spec 001033), and no cost-center action changes the cost center while the
application sits in a vote state whose Gremium comes from the cost center.
The dispatcher logs an error of a single action and never propagates it. A failed action
must not roll back the committed state change.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.applications.models import Application
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_models import Budget, FiscalYear
from app.modules.budget.tree_rules import _SEP
from app.modules.flow.context import committee_ids_for_sub
from app.modules.flow.dispatch import DispatchedAction
from app.modules.flow.vote_gremium import fill_snapshot, in_budget_vote_state
from app.modules.meetings.agenda_service import AgendaService
from app.modules.meetings.models import Meeting
from app.settings import get_settings
from app.shared.errors import ConflictError, NotFoundError

logger = logging.getLogger("app.flow.actions")

#: Audit actor of the money mutations that the flow engine makes itself. A transition side
#: effect has no human principal, and every budget mutation needs an audit trail.
_FLOW_ACTOR = "system:flow"


@dataclass(frozen=True, slots=True)
class FlowExtrasActionDispatcher:
    """`ActionDispatcher` for the budget and agenda actions.

    It handles `addToNextSession`, `assignBudget`, `assignBudgetFromField`,
    `assignBudgetFromApplicantGremium` and `assignBudgetFromMap`. Every other action type is
    a no-op.
    """

    sessionmaker: async_sessionmaker[AsyncSession]

    async def dispatch(self, actions: Sequence[DispatchedAction]) -> None:
        """Run each action and log the failure of a single action.

        A failed action must not undo the committed state change, and it must not block the
        remaining actions of the transition. So the method catches every error of an action.
        """
        for action in actions:
            try:
                match action.type:
                    case "addToNextSession":
                        await self._add_to_next_session(action)
                    case "assignBudget":
                        await self._assign_budget(action)
                    case "assignBudgetFromField":
                        await self._assign_budget_from_field(action)
                    case "assignBudgetFromApplicantGremium":
                        await self._assign_budget_from_applicant_gremium(action)
                    case "assignBudgetFromMap":
                        await self._assign_budget_from_map(action)
                    case _:
                        pass
            except Exception:
                logger.exception(
                    "flow action %s failed (key=%s) — skipped",
                    action.type,
                    action.idempotency_key,
                )

    async def _add_to_next_session(self, action: DispatchedAction) -> None:
        """Append the application to the next planned meeting of the agenda Gremium.

        `Meeting.date` is a local calendar day, so the method compares it with the local date.
        Only a `planned` meeting takes a new agenda item. A live or closed meeting of today is
        not "the next session".
        """
        today = datetime.now(ZoneInfo(get_settings().local_timezone)).date()
        async with self.sessionmaker() as session:
            gremium_id = await self._agenda_gremium(session, action)
            if gremium_id is None:
                return
            meeting = await session.scalar(
                select(Meeting)
                .where(
                    Meeting.gremium_id == gremium_id,
                    Meeting.date.is_not(None),
                    Meeting.date >= today,
                    Meeting.status == "planned",
                )
                .order_by(Meeting.date.asc(), Meeting.start_time.asc().nullslast())
                .limit(1)
            )
            if meeting is None:
                logger.warning(
                    "addToNextSession: no upcoming meeting for gremium %s — skipped",
                    gremium_id,
                )
                return
            try:
                await AgendaService(session).add(meeting.id, application_id=action.application_id)
            except (NotFoundError, ConflictError) as exc:
                logger.warning(
                    "addToNextSession: could not add application %s to meeting %s: %s",
                    action.application_id,
                    meeting.id,
                    exc,
                )

    @staticmethod
    async def _agenda_gremium(session: AsyncSession, action: DispatchedAction) -> UUID | None:
        """Return the Gremium of an `addToNextSession` action, or `None` to skip it.

        An explicit `gremiumId` wins. Without one the action takes the snapshot
        `application.vote_gremium_id`: the engine set it in the transaction of the
        state change, before this post-commit dispatch.
        """
        if "gremiumId" not in action.params:
            gremium_id = await session.scalar(
                select(Application.vote_gremium_id).where(Application.id == action.application_id)
            )
            if gremium_id is None:
                logger.warning(
                    "addToNextSession: application %s has no vote Gremium — skipped",
                    action.application_id,
                )
            return gremium_id
        gremium_ref = action.params.get("gremiumId")
        if not gremium_ref:
            logger.warning("addToNextSession with an empty 'gremiumId' — skipped")
            return None
        try:
            return UUID(str(gremium_ref))
        except ValueError:
            logger.warning("addToNextSession invalid gremiumId %r — skipped", gremium_ref)
            return None

    async def _assign_budget_from_applicant_gremium(self, action: DispatchedAction) -> None:
        """Assign the single cost center that a Gremium of the applicant decides on.

        The candidates are the active nodes whose OWN `decision_gremium_id` (not an
        inherited one) is a Gremium where the applicant is a member now. An optional
        `parentId` limits the search to that node and its subtree. Exactly one
        candidate gets assigned. Zero or several candidates assign nothing and give a
        log line: a person then assigns the cost center by hand.
        """
        parent_ref = action.params.get("parentId")
        async with self.sessionmaker() as session:
            app = await session.get(Application, action.application_id)
            if app is None:
                logger.warning(
                    "assignBudgetFromApplicantGremium: application %s missing — skipped",
                    action.application_id,
                )
                return
            gremien = await _applicant_gremien(session, app.created_by)
            if not gremien:
                logger.info(
                    "assignBudgetFromApplicantGremium: applicant of %s has no Gremium — "
                    "nothing assigned",
                    app.id,
                )
                return
            parent_path = await _parent_path(session, parent_ref) if parent_ref else None
            if parent_ref and parent_path is None:
                logger.warning(
                    "assignBudgetFromApplicantGremium: parent %r missing — skipped",
                    parent_ref,
                )
                return
            subtree = (
                (
                    or_(
                        Budget.tree_path == parent_path,
                        Budget.tree_path.like(parent_path + _SEP + "%"),
                    ),
                )
                if parent_path is not None
                else ()
            )
            stmt = select(Budget.id).where(
                Budget.active.is_(True), Budget.decision_gremium_id.in_(gremien), *subtree
            )
            matches = list((await session.scalars(stmt)).all())
            if len(matches) != 1:
                logger.info(
                    "assignBudgetFromApplicantGremium: %d matching cost centers for "
                    "application %s — nothing assigned",
                    len(matches),
                    app.id,
                )
                return
            if await self._assign_node(session, app, matches[0], source="flow:applicantGremium"):
                await session.commit()

    async def _assign_budget_from_map(self, action: DispatchedAction) -> None:
        """Assign the cost center that `map` gives for the value of a form field.

        The admin maintains the map, so the target is always a curated node. A field
        value without an entry, an empty value or a list value assigns nothing.
        """
        field = action.params.get("field")
        mapping = action.params.get("map")
        if not field or not isinstance(mapping, dict):
            logger.warning("assignBudgetFromMap without 'field' or 'map' — skipped")
            return
        async with self.sessionmaker() as session:
            app = await session.get(Application, action.application_id)
            if app is None:
                logger.warning(
                    "assignBudgetFromMap: application %s missing — skipped",
                    action.application_id,
                )
                return
            raw = app.data.get(str(field)) if isinstance(app.data, dict) else None
            if raw is None or isinstance(raw, (list, dict)) or str(raw) not in mapping:
                logger.info(
                    "assignBudgetFromMap: no map entry for field %r of application %s — "
                    "nothing assigned",
                    field,
                    app.id,
                )
                return
            budget_id = _parse_budget_uuid(
                f"assignBudgetFromMap field {field!r}", mapping[str(raw)]
            )
            if budget_id is None:
                return
            if await self._assign_node(session, app, budget_id, source="flow:map"):
                await session.commit()

    async def _assign_budget(self, action: DispatchedAction) -> None:
        budget_id = _parse_budget_uuid("assignBudget", action.params.get("budgetId"))
        if budget_id is None:
            return
        await self._do_assign(action.application_id, budget_id, source="flow")

    async def _assign_budget_from_field(self, action: DispatchedAction) -> None:
        """Assign the cost center that a form field holds.

        The field is a picker such as `gremium_select` or `budget_select`. One dynamic
        pick replaces many fixed triage edges in the flow graph.

        The applicant controls the field value, so the handler accepts only the set that
        the form offered (see `budget.form_options.budget_field_options`). It skips the action
        (fail closed) when the node is missing, inactive or Intern (spec 003012). It also does not
        overwrite a different cost center that the application already has, because a staff
        decision wins over an applicant value.
        """
        field = action.params.get("field")
        if not field:
            logger.warning("assignBudgetFromField without 'field' — skipped")
            return
        async with self.sessionmaker() as session:
            app = await session.get(Application, action.application_id)
            if app is None:
                logger.warning(
                    "assignBudgetFromField: application %s missing — skipped",
                    action.application_id,
                )
                return
            raw = app.data.get(str(field)) if isinstance(app.data, dict) else None
            budget_id = _parse_budget_uuid(f"assignBudgetFromField field {field!r}", raw)
            if budget_id is None:
                return
            node = await session.get(Budget, budget_id)
            if node is None or not node.active:
                logger.warning(
                    "assignBudgetFromField: budget %s missing or inactive — skipped",
                    budget_id,
                )
                return
            if await _is_internal(session, node, frozenset()):
                logger.warning(
                    "assignBudgetFromField: budget %s is internal — skipped (spec 003012)",
                    budget_id
                )
                return
            if app.budget_id is not None and app.budget_id != node.id:
                logger.warning(
                    "assignBudgetFromField: application %s already has budget %s — "
                    "no overwrite with %s",
                    app.id,
                    app.budget_id,
                    node.id,
                )
                return
            if await self._assign_node(session, app, budget_id, source="flow:field"):
                await session.commit()

    async def _do_assign(self, application_id: UUID, budget_id: UUID, *, source: str) -> None:
        async with self.sessionmaker() as session:
            app = await session.get(Application, application_id)
            if app is None:
                logger.warning("assignBudget: application %s missing — skipped", application_id)
                return
            if await self._assign_node(session, app, budget_id, source=source):
                await session.commit()

    async def _assign_node(
        self, session: AsyncSession, app: Application, budget_id: UUID, *, source: str
    ) -> bool:
        """Assign the cost center and its current fiscal year, then write the audit.

        The call is idempotent. A retry of the same action (same idempotency key)
        finds the cost center already set and changes nothing, so it writes no second
        audit entry.

        The method locks and re-reads the row. A concurrent state change into a vote state then
        waits for this commit, or this read sees it. The method skips the change while the
        deciding Gremium of the running vote comes from the current cost center
        (`application.vote_gremium_id`), and when the fiscal year is closed, because a closed
        fiscal year is frozen. The manual route gives 409 in both cases. It sets the current fiscal
        year, and it skips the change when the budget has no current year that a booking can
        take (`BudgetTreeService.choosable_years`, spec 000879). The audit entry
        mirrors `BudgetTreeService`, because every money mutation needs an audit trail.

        Returns:
            `True` after the assignment. The caller commits. `False` when the node is
            missing, the application is of a type without money (spec 001033), the
            application sits in a closed fiscal year, the budget has no current fiscal
            year that a booking can take, the cost center has cost centers below it
            (spec 001031) or is income in that year (spec 001030), or the application already has
            this cost center.
            Nothing changed in that case.
        """
        node = await session.get(Budget, budget_id)
        if node is None:
            logger.warning("assignBudget: budget %s missing — skipped", budget_id)
            return False
        await session.get(Application, app.id, with_for_update=True, populate_existing=True)
        if await in_budget_vote_state(session, app):
            logger.warning(
                "assignBudget: application %s is in a vote whose Gremium comes from "
                "the cost center — no change",
                app.id,
            )
            return False
        if app.fiscal_year_id is not None:
            current_fy = await session.get(FiscalYear, app.fiscal_year_id)
            if current_fy is not None and current_fy.closed_at is not None:
                logger.warning(
                    "assignBudget: application %s sits in a closed fiscal year — no change",
                    app.id,
                )
                return False
        if app.budget_id == node.id:
            logger.info(
                "assignBudget: application %s already has budget %s — no change",
                app.id,
                node.id,
            )
            return False
        top = await self._top_level(session, node)
        today = datetime.now(ZoneInfo(get_settings().local_timezone)).date()
        tree = BudgetTreeService(session)
        if not await tree.takes_cost_centre(app):
            logger.info(
                "assignBudget: application %s is of a type without money — skipped",
                app.id,
            )
            return False
        current = [
            f.id for f in await tree.choosable_years(top) if f.start_date <= today <= f.end_date
        ]
        if not current:
            logger.warning(
                "assignBudget: budget %s has no current fiscal year that a booking can "
                "take — skipped",
                node.id,
            )
            return False
        if not await tree.is_leaf(node, current[0]):
            logger.warning(
                "assignBudget: budget %s has cost centers below it — skipped",
                node.id,
            )
            return False
        if await tree.is_income(node, current[0]):
            logger.warning(
                "assignBudget: budget %s is income in the current fiscal year — skipped",
                node.id,
            )
            return False
        app.budget_id = node.id
        app.fiscal_year_id = current[0]
        await audit_record(
            session,
            actor=_FLOW_ACTOR,
            action=AuditAction.BUDGET_ASSIGN,
            target_type="application",
            target_id=str(app.id),
            data={
                "budgetId": str(app.budget_id),
                "fiscalYearId": (
                    str(app.fiscal_year_id) if app.fiscal_year_id is not None else None
                ),
                "source": source,
            },
        )
        await fill_snapshot(session, app)
        return True

    @staticmethod
    async def _top_level(session: AsyncSession, node: Budget) -> Budget:
        """Walk the parent chain up to the top-level node (`parent_id IS NULL`)."""
        return await _walk_up(session, node, frozenset())


async def _walk_up(session: AsyncSession, node: Budget, seen: frozenset[UUID]) -> Budget:
    """Return the top-level ancestor of `node`, one parent per call.

    `seen` holds the nodes passed so far. A cycle or a missing parent stops the walk at the
    current node, so broken data never loops.
    """
    parent = (
        await session.get(Budget, node.parent_id)
        if node.parent_id is not None and node.parent_id not in seen
        else None
    )
    return node if parent is None else await _walk_up(session, parent, seen | {node.id})


async def _is_internal(session: AsyncSession, node: Budget, seen: frozenset[UUID]) -> bool:
    """Say if `node` or a node above it has the switch "Intern" on (spec 003011).

    `seen` stops a cycle the same way as in `_walk_up`.
    """
    if node.internal:
        return True
    parent = (
        await session.get(Budget, node.parent_id)
        if node.parent_id is not None and node.parent_id not in seen
        else None
    )
    return parent is not None and await _is_internal(session, parent, seen | {node.id})


async def _parent_path(session: AsyncSession, parent_ref: object) -> str | None:
    """Return the tree path of the `parentId` node, or `None` when it does not resolve."""
    parent_id = _parse_budget_uuid("assignBudgetFromApplicantGremium parentId", parent_ref)
    return (
        await session.scalar(select(Budget.tree_path).where(Budget.id == parent_id))
        if parent_id is not None
        else None
    )


async def _applicant_gremien(session: AsyncSession, sub: str | None) -> list[UUID]:
    """Return the Gremien where the applicant is a member now (as `applicantCommitteeIs`)."""
    return [UUID(g) for g in await committee_ids_for_sub(session, sub)]


def _parse_budget_uuid(label: str, ref: object) -> UUID | None:
    """Parse a budget reference into a UUID.

    An empty or invalid reference gives a log line and `None` (fail-closed). A value
    from a form field can be missing or garbage. The application then stays without a
    cost center. The budget guard is fail-closed itself.
    """
    if not ref:
        logger.warning("%s: empty budget reference — skipped", label)
        return None
    try:
        return UUID(str(ref))
    except ValueError:
        logger.warning("%s: invalid budget id %r — skipped", label, ref)
        return None
