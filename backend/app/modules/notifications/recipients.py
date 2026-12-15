"""Resolve rule ``recipients`` specs to concrete mail addresses from the DB.

Recipient kinds:

``{"kind":"group","ref":"stupa"}``: principals in the OIDC group ``ref``.
``{"kind":"role","ref":"<id or key>"}``: holders of the role ``ref`` (a role id, or the
key of a role of the root team).
``{"kind":"gremium","ref":"<id>"}``: the members that the team ``ref`` counts.
``{"kind":"email","ref":"a@b.c"}``: one fixed literal address.
``{"kind":"permission","ref":"x.y"}``: active principals that hold the permission.

Three kinds need an application: ``applicant``, ``voteGremium`` and ``budgetGremium``.
The resolver does not read an application. The caller gives it an expander
(`app.modules.applications.mail_data.application_specs`) that turns such a spec into
plain specs. Without an expander these kinds give no address.

The resolver removes duplicates and sorts the result. It drops empty addresses.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal
from app.modules.teams import holders


def principals_with_permission_stmt(perm: str) -> Select[str | None]:
    """Select the mails of the active accounts that hold ``perm`` (spec 003522).

    A permission of the scope ``organisation`` comes from the roles of the root team;
    the role ``admin`` holds each of them by its rows (spec 003539).
    """
    return select(Principal.email).where(
        Principal.id.in_(holders.permission_holder_ids_stmt(perm)),
        Principal.email.is_not(None),
    )


def principal_rows_with_permission_stmt(
    perm: str,
) -> Select[uuid.UUID, str, str | None, list[str] | None]:
    """Select the identity rows ``(id, sub, email, oidc_groups)`` of the holders of ``perm``.

    The caller resolves the roles and the teams that the guard evaluation needs. A
    holder is a candidate only: a guard must still fire before it receives mail.
    """
    return select(Principal.id, Principal.sub, Principal.email, Principal.oidc_groups).where(
        Principal.id.in_(holders.permission_holder_ids_stmt(perm)),
        Principal.email.is_not(None),
    )


#: Turns a spec that needs an application (``applicant``, ``voteGremium``,
#: ``budgetGremium``) into plain specs. `app.modules.applications.mail_data` has it.
type SpecExpander = Callable[[AsyncSession, str, uuid.UUID], Awaitable[list[dict[str, Any]]]]


@dataclass(frozen=True, slots=True)
class RecipientResolver:
    """Resolve recipient specs against the DB."""

    session: AsyncSession
    expand: SpecExpander | None = None

    async def resolve(
        self,
        specs: list[dict[str, Any]],
        *,
        application_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> list[str]:
        """Resolve all specs into a sorted address list without duplicates.

        An unknown or incomplete spec is ignored, so the rule stays valid.
        """
        found = [await self._resolve_spec(spec, application_id) for spec in specs]
        return sorted({e for emails in found for e in emails if e})

    async def _resolve_spec(
        self, spec: dict[str, Any], application_id: uuid.UUID | None
    ) -> list[str]:
        """Return the addresses of one spec; an unknown or incomplete spec gives none."""
        match spec.get("kind"), spec.get("ref"), application_id:
            case "group", ref, _ if ref:
                return await self._emails_for_group(str(ref))
            case "role", ref, _ if ref:
                return await self._emails_for_role(str(ref))
            case "gremium", ref, _ if ref:
                return await self._emails_for_gremium(str(ref))
            case "email", ref, _ if ref:
                return [str(ref).strip()]
            case "permission", ref, _ if ref:
                return await self._emails_for_permission(str(ref))
            case kind, _, app_id if app_id is not None and self.expand is not None:
                plain = await self.expand(self.session, str(kind), app_id)
                found = [await self._resolve_spec(spec, None) for spec in plain]
                return [email for emails in found for email in emails]
            case _:
                return []

    async def _emails_for_group(self, group: str) -> list[str]:
        rows = (
            (
                await self.session.execute(
                    select(Principal.email).where(
                        Principal.oidc_groups.contains([group]),
                        Principal.email.is_not(None),
                    )
                )
            ).scalars()
        ).all()
        return [e for e in rows if e]

    async def _emails_for_role(self, role_ref: str) -> list[str]:
        """Return the addresses of the holders of a role: a role id or a key of the root team."""
        ids = await holders.role_ref_holder_ids(self.session, role_ref)
        return await self._emails_of(ids)

    async def _emails_of(self, ids: set[uuid.UUID]) -> list[str]:
        if not ids:
            return []
        rows = (
            await self.session.execute(
                select(Principal.email).where(Principal.id.in_(ids), Principal.email.is_not(None))
            )
        ).scalars()
        return [e for e in rows.all() if e]

    async def _emails_for_gremium(self, gremium_ref: str) -> list[str]:
        """Return the addresses of the members that the team counts (spec 003563)."""
        try:
            gremium_id = uuid.UUID(gremium_ref)
        except (ValueError, AttributeError):
            return []
        members = await holders.counted_member_ids_stmt(self.session, gremium_id)
        rows = (
            await self.session.execute(
                select(Principal.email).where(
                    Principal.id.in_(members), Principal.email.is_not(None)
                )
            )
        ).scalars()
        return [e for e in rows.all() if e]

    async def _emails_for_permission(self, perm: str) -> list[str]:
        """Return the addresses of the active accounts that hold ``perm``."""
        rows = (await self.session.execute(principals_with_permission_stmt(perm))).scalars().all()
        return [e for e in rows if e]
