"""The gate of the audience of an Antragsart for the apply routes (spec 003451).

``applications`` sits above ``application_types`` and ``teams``, so it joins the audience
condition with the read of the teams of a person. A team counts for a person who holds
``team.view`` through a role of the team (spec 003708).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.application_types.audience import may_file
from app.modules.teams.members import view_team_ids
from app.shared.errors import NotFoundError

if TYPE_CHECKING:
    from app.modules.auth.principal import Principal

#: The gate of the apply routes: raise ``NotFoundError`` for a type outside the audience.
TypeGate = Callable[[AsyncSession, "Principal | None", UUID], Awaitable[None]]

#: These permissions read the form of every Antragsart: the admin preview and the
#: capture on behalf of an applicant (spec 003451).
FORM_OF_EVERY_TYPE: tuple[str, ...] = ("org.admin.form.manage", "org.application.create_on_behalf")


async def check_may_file(session: AsyncSession, principal: Principal | None, type_id: UUID) -> None:
    """Refuse a type outside the audience of the person like an unknown type.

    Raises:
        NotFoundError: The audience of the type does not hold the person.
    """
    if not await may_file(session, principal, type_id, view_team_ids):
        raise NotFoundError(f"application type {type_id} not found")


async def may_read_form(session: AsyncSession, principal: Principal | None, type_id: UUID) -> bool:
    """Tell if the person reads the form of the type for a submission (spec 003451)."""
    if principal is not None and any(principal.has(p) for p in FORM_OF_EVERY_TYPE):
        return True
    return await may_file(session, principal, type_id, view_team_ids)


def get_type_gate() -> TypeGate:
    """Return the gate of the create and the type change (spec 003451).

    A dependency, so a unit test of a route replaces it.
    """
    return check_may_file
