"""A person on the wire: ``PersonRef`` and its batch resolver.

A person reference names an account by id and display name, never by ``sub`` and
never by e-mail unless the reference is the only name left. The display name is the
name of the account, else its e-mail. An erased account (no name and no e-mail) or
an id without a row gives ``principalId: null, displayName: null``; the frontend
shows that as "Gelöschte Person".
"""

from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.teams import holders
from app.shared.schemas import FrozenCamelModel
from app.shared.search import escape_like

#: The key of the admin role. It holds every permission, so it counts as a holder.
ADMIN_ROLE_KEY = "admin"

#: The most persons that a picker shows.
PICKER_PEOPLE = 10


class PersonRef(FrozenCamelModel, frozen=True):
    """A person on a card, a comment or an event. null/null is a deleted person."""

    principal_id: UUID | None = Field(default=None, serialization_alias="principalId")
    display_name: str | None = Field(default=None, serialization_alias="displayName")


DELETED_PERSON = PersonRef(principal_id=None, display_name=None)


def person_of(principal_id: UUID, display_name: str | None, email: str | None) -> PersonRef:
    """Build the reference of one account row (deleted when it has no name left)."""
    name = display_name or email
    if not name:
        return DELETED_PERSON
    return PersonRef(principal_id=principal_id, display_name=name)


async def person_refs(session: AsyncSession, ids: Iterable[UUID | None]) -> dict[UUID, PersonRef]:
    """Resolve principal ids to references in one query.

    An id without a row maps to the deleted person, so a caller can index the result
    with every id it passed.
    """
    wanted = {pid for pid in ids if pid is not None}
    if not wanted:
        return {}
    rows = (
        await session.execute(
            select(PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email).where(
                PrincipalRow.id.in_(wanted)
            )
        )
    ).all()
    found = {pid: person_of(pid, name, email) for pid, name, email in rows}
    return {pid: found.get(pid, DELETED_PERSON) for pid in wanted}


async def active_people(session: AsyncSession, q: str) -> list[tuple[UUID, str]]:
    """Search the active accounts by name, for a picker of persons.

    The search needs two characters and answers at most ten names, never an e-mail address.
    """
    term = q.strip()
    if len(term) < 2:
        return []
    rows = await session.execute(
        select(PrincipalRow.id, PrincipalRow.display_name)
        .where(
            PrincipalRow.active.is_(True),
            PrincipalRow.merged_into.is_(None),
            PrincipalRow.display_name.ilike(f"%{escape_like(term)}%", escape="\\"),
        )
        .order_by(PrincipalRow.display_name, PrincipalRow.id)
        .limit(PICKER_PEOPLE)
    )
    return [(pid, name or "") for pid, name in rows]


async def permission_holders(
    session: AsyncSession, perm: str, *, principal_id: UUID | None = None
) -> list[tuple[UUID, str | None, str | None]]:
    """Return ``(id, display_name, email)`` of the active holders of a permission.

    The holder query of the module ``teams`` answers (spec 003706): the roles of the
    root team, the role ``admin`` included by its rows. A merged or inactive account
    never counts. ``principal_id`` narrows the result to one account.
    """
    stmt = select(PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email).where(
        PrincipalRow.id.in_(holders.permission_holder_ids_stmt(perm)),
        *(() if principal_id is None else (PrincipalRow.id == principal_id,)),
    )
    return [(pid, name, email) for pid, name, email in (await session.execute(stmt)).all()]
