"""The link of an Event to a pretix event or a date and its field `Einnahmen-Kostenstelle`.

A link keeps the organizer of the connection and sets the shop of an Event without one to
the public address of the pretix event, for a date with the id of the date added
(spec 003083), only when it is an http or https address like each shop of an Event. A series
belongs either as a whole or date by date to Events: `set_link` checks it under a lock of the
pretix event. Two Events that take the same pretix event or date at once get 409
`pretix_event_taken`, also from the unique key. Each change writes an
audit entry with the Event and the person (spec 003090). The caller checks the rights; no
function here commits.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.budget.tree_models import Budget
from app.modules.events.models import Event
from app.modules.events.rules import shop_valid
from app.modules.pretix.client import PretixEvent, SubEvent
from app.modules.pretix.models import PretixEventLink
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem


async def link_of(session: AsyncSession, event_id: uuid.UUID) -> PretixEventLink | None:
    """Return the link of an Event, else None."""
    return await session.scalar(
        select(PretixEventLink)
        .where(PretixEventLink.event_id == event_id)
        .execution_options(populate_existing=True)
    )


async def require_link(session: AsyncSession, event_id: uuid.UUID) -> PretixEventLink:
    """Return the link of an Event.

    Raises:
        NotFoundError: The Event has no link (404 `pretix_link_missing`).
    """
    found = await link_of(session, event_id)
    if found is None:
        raise NotFoundError("The Veranstaltung has no pretix event.", code="pretix_link_missing")
    return found


def _taken() -> ConflictError:
    return ConflictError("Another Veranstaltung links it.", code="pretix_event_taken")


async def check_free(
    session: AsyncSession,
    event_id: uuid.UUID,
    organizer: str,
    slug: str,
    subevent_id: int | None = None,
) -> None:
    """Refuse a pretix event or a date that another Event links (spec 003083).

    The whole series is taken by a link of any of its dates, and each date by a link of the
    whole series.

    Raises:
        ConflictError: 409 `pretix_event_taken`.
    """
    clash = (
        or_(PretixEventLink.subevent_id.is_(None), PretixEventLink.subevent_id == subevent_id)
        if subevent_id is not None
        else None
    )
    owner = await session.scalar(
        select(PretixEventLink.event_id)
        .where(
            PretixEventLink.organizer == organizer,
            PretixEventLink.slug == slug,
            PretixEventLink.event_id != event_id,
            *((clash,) if clash is not None else ()),
        )
        .limit(1)
    )
    if owner is not None:
        raise _taken()


async def _lock(session: AsyncSession, organizer: str, slug: str) -> None:
    """Hold a lock of the pretix event until the end of the transaction."""
    await session.execute(
        select(func.pg_advisory_xact_lock(func.hashtext(f"pretix-link:{organizer}:{slug}")))
    )


def shop_of(found: PretixEvent, date: SubEvent | None) -> str | None:
    """The public address of the pretix event, for a date with its id and `/` added."""
    if found.public_url is None:
        return None
    if date is None:
        return found.public_url
    return f"{found.public_url.rstrip('/')}/{date.id}/"


async def set_link(
    session: AsyncSession,
    event: Event,
    organizer: str,
    found: PretixEvent,
    sub: str,
    date: SubEvent | None = None,
) -> PretixEventLink:
    """Link the Event to the pretix event or one of its dates; a new target drops the sales.

    Raises:
        ConflictError: Another Event links the pretix event, the date, the whole series
            or one of its dates (409 `pretix_event_taken`).
    """
    await _lock(session, organizer, found.slug)
    await check_free(session, event.id, organizer, found.slug, date.id if date else None)
    actor = await session.scalar(select(PrincipalRow.id).where(PrincipalRow.sub == sub))
    values = {
        "organizer": organizer,
        "slug": found.slug,
        "name": found.name,
        "date_from": found.date_from,
        "subevent_id": date.id if date else None,
        "subevent_name": date.name if date else None,
        "subevent_date": date.date_from if date else None,
        "created_by": actor,
    }
    before = await link_of(session, event.id)
    target = (found.slug, organizer, date.id if date else None)
    moved = before is not None and (before.slug, before.organizer, before.subevent_id) != target
    statement = (
        pg_insert(PretixEventLink)
        .values(id=uuid.uuid4(), event_id=event.id, **values)
        .on_conflict_do_update(
            index_elements=[PretixEventLink.event_id],
            set_={
                **values,
                **({"sales": None, "sales_ok_at": None, "income_read_at": None} if moved else {}),
            },
        )
    )
    try:
        async with session.begin_nested():
            await session.execute(statement)
    except IntegrityError as exc:
        raise _taken() from exc
    shop = shop_of(found, date)
    if event.shop_url is None and shop is not None and shop_valid(shop):
        await session.execute(
            update(Event)
            .where(Event.id == event.id)
            .values(shop_url=shop, version=Event.version + 1)
        )
    await audit_record(
        session,
        actor=sub,
        action=AuditAction.PRETIX_LINK,
        target_type="event",
        target_id=str(event.id),
        data={
            "organizer": organizer,
            "slug": found.slug,
            **({"subeventId": date.id} if date else {}),
        },
    )
    return await require_link(session, event.id)


async def remove_link(session: AsyncSession, event_id: uuid.UUID, sub: str) -> None:
    """Remove the link of an Event and write the audit entry."""
    link = await require_link(session, event_id)
    await session.execute(delete(PretixEventLink).where(PretixEventLink.id == link.id))
    await audit_record(
        session,
        actor=sub,
        action=AuditAction.PRETIX_UNLINK,
        target_type="event",
        target_id=str(event_id),
        data={"slug": link.slug, **({"subeventId": link.subevent_id} if link.subevent_id else {})},
    )


async def set_income_budget(
    session: AsyncSession, event_id: uuid.UUID, budget_id: uuid.UUID | None, sub: str
) -> PretixEventLink:
    """Set the field `Einnahmen-Kostenstelle` of a linked Event (spec 003086).

    Raises:
        NotFoundError: The Event has no link.
        ValidationProblem: The cost centre does not exist (422 `budget_not_found`).
    """
    link = await require_link(session, event_id)
    if budget_id is not None and await session.get(Budget, budget_id) is None:
        raise ValidationProblem(
            "The cost centre does not exist.",
            code="budget_not_found",
            errors=[{"field": "budgetId", "msg": "not found"}],
        )
    await session.execute(
        update(PretixEventLink)
        .where(PretixEventLink.id == link.id)
        .values(income_budget_id=budget_id, income_read_at=None)
    )
    await audit_record(
        session,
        actor=sub,
        action=AuditAction.PRETIX_LINK,
        target_type="event",
        target_id=str(event_id),
        data={"slug": link.slug, "incomeBudgetId": str(budget_id) if budget_id else None},
    )
    return await require_link(session, event_id)


async def mark_refreshed(
    session: AsyncSession, link: PretixEventLink | None, now: datetime
) -> None:
    """Keep the moment of the action `Aktualisieren` of an Event."""
    if link is not None:
        await session.execute(
            update(PretixEventLink).where(PretixEventLink.id == link.id).values(refreshed_at=now)
        )
