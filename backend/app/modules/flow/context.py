"""Guard-context assembly for the flow engine.

`eval_guard` is a pure function over a `GuardContext` (`app.shared.guards`). This module
fills that context from the application, the triggering principal, and derived facts.
The facts are actor roles and Teams (manual transitions only), applicant roles and
Teams, budget fit, the Team of the current vote, whether the cost center has a
deciding Team, and form field values and types for `compare`.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

from sqlalchemy import case, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.application_types.models import ApplicationType
from app.modules.applications.decision import committed_amount
from app.modules.applications.models import Application
from app.modules.auth.principal import Principal
from app.modules.budget.decision import effective_decision_team
from app.modules.budget.tree.stored import StoredOps
from app.modules.budget.tree_models import Budget, BudgetAllocation, BudgetExpense, FiscalYear
from app.modules.files.models import Attachment
from app.modules.flow.models import State
from app.modules.forms.models import FormField
from app.modules.teams import holders
from app.shared.guards import GuardContext

#: Form field type to `compare` value type: number, currency, date, text or bool.
_FIELD_TYPE_MAP: dict[str, str] = {
    "number": "number",
    "currency": "currency",
    "funding": "currency",
    "date": "date",
    "checkbox": "bool",
    "boolean": "bool",
}


def _compare_type(field_type: str) -> str:
    """Map a form field type to a `compare` value type. The default is `text`."""
    return _FIELD_TYPE_MAP.get(field_type, "text")


async def _team_ids(
    session: AsyncSession, sub: str | None, permission: str | None
) -> frozenset[str]:
    if not sub:
        return frozenset()
    account = await holders.account_id_of_sub(session, sub)
    if account is None:
        return frozenset()
    teams = await holders.team_ids_of_account(session, account, permission=permission)
    return frozenset(str(g) for g in teams)


async def team_ids_for_sub(session: AsyncSession, sub: str | None) -> frozenset[str]:
    """Return the Team ids where a role of the team gives `sub` ``team.view`` (spec 003708).

    The guard ``isInTeam`` reads this set.
    """
    return await _team_ids(session, sub, holders.TEAM_VIEW)


async def member_team_ids_for_sub(session: AsyncSession, sub: str | None) -> frozenset[str]:
    """Return the ids of the Teams of `sub`, with each membership.

    The guards ``applicantTeamIs`` and ``isInVoteTeam`` and the action
    ``assignBudgetFromApplicantTeam`` read this set: spec 003708 puts ``team.view`` only
    on ``isInTeam``.
    """
    return await _team_ids(session, sub, None)


async def _budget_fits(session: AsyncSession, app: Application) -> bool:
    """Return True when the committed amount fits the free remainder of the cost center.

    The committed amount is the approved amount of the decision (a vote proposal
    or the decision of a manual transition sets it before the guard runs), else the
    requested amount. The available amount is the node allocation minus expenses plus
    income for the fiscal year. This is the same direction as
    `tree_rules.node_available`. A missing budget, fiscal year or amount gives `False`
    (fail-closed).
    """
    amount = committed_amount(app.amount, getattr(app, "approved_amount", None))
    if app.budget_id is None or app.fiscal_year_id is None or amount is None:
        return False
    allocated = await session.scalar(
        select(BudgetAllocation.allocated).where(
            BudgetAllocation.budget_id == app.budget_id,
            BudgetAllocation.fiscal_year_id == app.fiscal_year_id,
        )
    )
    flow = await session.scalar(
        select(
            func.coalesce(
                func.sum(
                    case(
                        (BudgetExpense.kind == "income", BudgetExpense.amount),
                        else_=-BudgetExpense.amount,
                    )
                ),
                Decimal(0),
            )
        ).where(
            BudgetExpense.budget_id == app.budget_id,
            BudgetExpense.fiscal_year_id == app.fiscal_year_id,
        )
    )
    available = (allocated or Decimal(0)) + (flow or Decimal(0))
    return amount <= available


async def _has_attachment(session: AsyncSession, app: Application) -> bool:
    """Report whether the application has at least one scanned, clean attachment.

    This backs the `attachmentPresent` guard, for example when receipts or offers are
    required. Only a file that ClamAV scanned and found clean counts. A file that
    still waits for the scan stays in quarantine and does not count. `storage_key IS
    NULL` marks an attachment that a ClamAV hit removed. Such an attachment does not
    count either. A draft of the wizard has no application and never counts.

    The clean check compares with `SCAN_RESULT_CLEAN` of the files service.
    """
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Attachment.application_id.is_not(None),
                    Attachment.application_id == app.id,
                    Attachment.storage_key.is_not(None),
                    Attachment.scanned.is_(True),
                    Attachment.scan_result == "clean",
                )
            )
        )
    )


async def missing_required_file(session: AsyncSession, app: Application) -> bool:
    """Report whether the Antrag may not leave its state for want of a file (spec 001732).

    It may not when its Antragsart has the switch "Anhang Pflicht", it stands in the
    initial state of the flow, and it has no bound file. A file that still waits for the
    scan counts, because the applicant uploads and submits in one go, and the scan
    result decides later; a file that ClamAV removed (`storage_key IS NULL`) does not.
    One query answers all three, so a fire costs one round trip more.
    """
    return bool(
        await session.scalar(
            select(
                exists().where(
                    ApplicationType.id == app.type_id,
                    ApplicationType.attachment_required.is_(True),
                )
                & exists().where(
                    State.id == app.current_state_id,
                    State.is_initial.is_(True),
                )
                & ~exists().where(
                    Attachment.application_id == app.id,
                    Attachment.storage_key.is_not(None),
                )
            )
        )
    )


async def _application_type_key(session: AsyncSession, app: Application) -> str | None:
    """Return the application type key, for example `qsm` or `vsm`.

    The `applicationTypeIs` guard reads this key. The result is `None` when the type
    does not resolve after data drift. The guard then falls back to `False`
    (fail-closed).
    """
    return await session.scalar(
        select(ApplicationType.key).where(ApplicationType.id == app.type_id)
    )


async def _field_types(session: AsyncSession, app: Application) -> dict[str, str]:
    """Return `{fieldKey: compareType}` for the pinned form plus the built-in `amount`."""
    rows = (
        await session.execute(
            select(FormField.key, FormField.type).where(
                FormField.form_version_id == app.form_version_id
            )
        )
    ).all()
    return {**{key: _compare_type(ftype) for key, ftype in rows}, "amount": "currency"}


async def _budget_aliases(session: AsyncSession, app: Application) -> frozenset[str]:
    """The stored cost centres that stand for the cost center of the application (spec 003287).

    The fiscal year is the one of the application, else the current year of its budget. A
    guard `budgetIs` with a stored cost centre holds when the stored one stands for the
    assigned cost center in that year, and fails when it does not resolve. The cost center
    of the application itself always holds, active or not.
    """
    node = await session.get(Budget, app.budget_id) if app.budget_id is not None else None
    if node is None:
        return frozenset()
    tree = StoredOps(session)
    year_id = app.fiscal_year_id or await tree.current_year(await tree.top_level(node))
    fy = await session.get(FiscalYear, year_id) if year_id is not None else None
    own = frozenset({str(node.id)})
    if fy is None:
        return own
    return own | frozenset(str(alias) for alias in await tree.stored_aliases(node.id, fy))


async def build_base_context(
    session: AsyncSession,
    app: Application,
    *,
    manual: bool,
) -> GuardContext:
    """Build the actor-free part of the guard context from the database and the application.

    The context holds every fact that comes from the application alone: applicant,
    budget and fields. The actor fields keep their empty defaults. Overlay
    them per actor with `with_actor`.
    """
    applicant_roles = await holders.role_refs_of_sub(session, app.created_by)
    applicant_teams = await member_team_ids_for_sub(session, app.created_by)
    application_type_key = await _application_type_key(session, app)
    has_attachment = await _has_attachment(session, app)
    data: dict[str, Any] = app.data if isinstance(app.data, dict) else {}
    field_values: dict[str, Any] = {**data, "amount": app.amount}
    field_types = await _field_types(session, app)

    return GuardContext(
        manual=manual,
        applicant_roles=applicant_roles,
        applicant_teams=applicant_teams,
        budget_id=str(app.budget_id) if app.budget_id is not None else None,
        budget_fits=await _budget_fits(session, app),
        application_type_key=application_type_key,
        has_attachment=has_attachment,
        field_values=field_values,
        field_types=field_types,
        vote_team_id=(str(app.vote_team_id) if app.vote_team_id is not None else None),
        budget_has_decision_team=(
            await effective_decision_team(session, app.budget_id) is not None
        ),
        budget_aliases=await _budget_aliases(session, app),
    )


def with_actor(
    ctx: GuardContext,
    *,
    roles: frozenset[str],
    teams: frozenset[str],
    is_applicant: bool,
    member_teams: frozenset[str] = frozenset(),
) -> GuardContext:
    """Overlay the actor facts on a base context (pure, no I/O).

    Actor gates apply only to manual transitions. On a non-manual context the actor
    fields stay empty whatever the arguments say. This keeps the guard fail-closed.
    """
    if not ctx.manual:
        return replace(
            ctx,
            roles=frozenset(),
            actor_teams=frozenset(),
            actor_member_teams=frozenset(),
            actor_is_applicant=False,
        )
    return replace(
        ctx,
        roles=roles,
        actor_teams=teams,
        actor_member_teams=member_teams,
        actor_is_applicant=is_applicant,
    )


async def build_context(
    session: AsyncSession,
    app: Application,
    principal: Principal,
    *,
    manual: bool,
    as_applicant: bool = False,
) -> GuardContext:
    """Build the full `GuardContext` from the database and the principal.

    `as_applicant=True` marks the magic-link holder as the applicant actor whatever
    `created_by` says. The link holder is the applicant for exactly this application.
    """
    base = await build_base_context(session, app, manual=manual)
    actor_teams = await team_ids_for_sub(session, principal.sub) if manual else frozenset()
    member_teams = await member_team_ids_for_sub(session, principal.sub) if manual else frozenset()
    return with_actor(
        base,
        roles=(
            await holders.role_refs_of_sub(session, principal.sub)
            if manual
            else frozenset(principal.roles)
        ),
        teams=actor_teams,
        member_teams=member_teams,
        is_applicant=as_applicant
        or (app.created_by is not None and principal.sub == app.created_by),
    )
