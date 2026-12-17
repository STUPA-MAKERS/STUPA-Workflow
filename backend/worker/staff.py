"""arq tasks of the feature Personal: the end of open entries, the preset and the retention.

``end_open_staff_entries`` runs every hour. It ends each entry that is still open after
the day of its begin at 23:59 of that day in the local time zone and gives it the mark
for an entry that the worker ended (spec 003606).

``fill_staff_free_days`` runs once a day. From 60 days before a new year on, it adds the
public holidays of the region for that year to the list of free days, once (spec 003608).

``purge_staff_data`` runs once a day. It deletes the data of each calendar year whose
time limit is over, after it stored the balances at the end of that year as start values
(spec 003628). It does not ask for the feature switch: the duties of data protection do
not depend on a switch (spec 000759).
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.document_store.service import (
    DocumentStore,
    drop_keys,
    remove_element_documents,
)
from app.modules.site_config.features import Feature
from app.modules.staff.documents import MONTH_FROM, REQUEST_FROM, StaffDocuments, make_pending
from app.modules.staff.ledger import load
from app.modules.staff.models import (
    StaffAbsence,
    StaffCorrection,
    StaffEmployment,
    StaffEntitlement,
    StaffMonth,
    StaffSettings,
    StaffStartValue,
    StaffTimeEntry,
)
from app.modules.staff.rows import put
from app.modules.staff.service import limits_of
from app.modules.staff.setup import fill_preset, stored_settings
from app.settings import Settings, load_settings
from worker.features import job_feature_on

logger = logging.getLogger("worker.staff")

#: The days before a new year from which the preset fills that year (spec 003608).
PRESET_LEAD_DAYS = 60


def _sessionmaker(ctx: dict[str, Any]) -> async_sessionmaker[AsyncSession]:
    """Return the DB sessionmaker (tests inject one via ``ctx['staff_sessionmaker']``)."""
    maker = ctx.get("staff_sessionmaker")
    return maker if maker is not None else get_sessionmaker()


def _zone() -> ZoneInfo:
    return ZoneInfo(load_settings().local_timezone)


async def end_open_staff_entries(ctx: dict[str, Any], now: datetime | None = None) -> int:
    """End each entry that is still open after the day of its begin (spec 003606).

    Returns:
        The number of ended entries. 0 while the feature is off.
    """
    maker = _sessionmaker(ctx)
    if not await job_feature_on(maker, Feature.STAFF):
        return 0
    zone = _zone()
    today = (now or datetime.now(UTC)).astimezone(zone).date()
    async with maker() as session:
        rows = (
            await session.scalars(
                select(StaffTimeEntry)
                .where(StaffTimeEntry.ends_at.is_(None), StaffTimeEntry.day < today)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for entry in rows:
            end = datetime.combine(entry.day, time(23, 59), tzinfo=zone)
            put(entry, ends_at=max(end, entry.begins_at + timedelta(minutes=1)), auto_end=True)
        await session.commit()
    if rows:
        logger.info("ended %d open staff entries", len(rows))
    return len(rows)


async def fill_staff_free_days(ctx: dict[str, Any], now: datetime | None = None) -> int:
    """Add the public holidays of the region for the next year, once (spec 003608).

    Returns:
        The number of added free days. 0 while the feature is off or no region is set.
    """
    maker = _sessionmaker(ctx)
    if not await job_feature_on(maker, Feature.STAFF):
        return 0
    today = (now or datetime.now(UTC)).astimezone(_zone()).date()
    year = today.year + 1
    if today < date(year, 1, 1) - timedelta(days=PRESET_LEAD_DAYS):
        return 0
    async with maker() as session:
        settings = await session.get(StaffSettings, 1)
        if settings is None or settings.region is None or year in settings.preset_years:
            return 0
        added = await fill_preset(session, settings, year)
        await session.commit()
    return added


def last_purged_year(today: date, retention_years: int) -> int:
    """Return the latest calendar year whose time limit is over on ``today``."""
    return today.year - retention_years - 1


async def _document_keys(
    session: AsyncSession, row: StaffEmployment, year: int | None
) -> list[str]:
    """Delete the documents of an employment up to the end of ``year``, or all of them.

    Returns:
        The storage keys of the deleted PDFs; the caller drops them after the commit.
    """
    absences = (
        await session.scalars(
            select(StaffAbsence.id).where(
                StaffAbsence.employment_id == row.id,
                *(() if year is None else (StaffAbsence.last_day <= date(year, 12, 31),)),
            )
        )
    ).all()
    months = (
        await session.scalars(
            select(StaffMonth.id).where(
                StaffMonth.employment_id == row.id,
                *(() if year is None else (StaffMonth.year <= year,)),
            )
        )
    ).all()
    return [
        *(await remove_element_documents(session, REQUEST_FROM, list(absences), None)),
        *(await remove_element_documents(session, MONTH_FROM, list(months), None)),
    ]


async def _purge_employment(
    session: AsyncSession, row: StaffEmployment, settings: StaffSettings, year: int
) -> tuple[bool, list[str]]:
    """Delete the data of one employment up to the end of ``year``.

    Returns:
        Whether the employment had data to delete, and the storage keys of its deleted
        documents.
    """
    end = date(year, 12, 31)
    first = date(year + 1, 1, 1)
    ledger = await load(session, row, limits_of(settings))
    old = (
        [e for e in ledger.entries if e.day <= end]
        or [a for a in ledger.absences if a.last_day <= end]
        or [c for c in ledger.corrections if c.on_date <= end]
        or [s for s in ledger.starts if s.on_date <= end]
    )
    months = (
        await session.scalars(
            select(StaffMonth.id).where(StaffMonth.employment_id == row.id, StaffMonth.year <= year)
        )
    ).all()
    if row.ends_on is not None and row.ends_on <= end:
        gone = await _document_keys(session, row, None)
        await session.delete(row)
        return True, gone
    if not old and not months:
        return False, []
    keys = await _document_keys(session, row, year)
    if row.starts_on <= end and not any(s.on_date == first for s in ledger.starts):
        session.add(
            StaffStartValue(
                employment_id=row.id,
                on_date=first,
                credit_minutes=ledger.credit(end),
                vacation_days=ledger.vacation(year).remaining + ledger.entitlement(year + 1)[0],
            )
        )
    for model, column in (
        (StaffTimeEntry, StaffTimeEntry.day),
        (StaffAbsence, StaffAbsence.last_day),
        (StaffCorrection, StaffCorrection.on_date),
        (StaffStartValue, StaffStartValue.on_date),
    ):
        await session.execute(delete(model).where(model.employment_id == row.id, column <= end))
    for model in (StaffMonth, StaffEntitlement):
        await session.execute(
            delete(model).where(model.employment_id == row.id, model.year <= year)
        )
    return True, keys


async def purge_staff_data(ctx: dict[str, Any], now: datetime | None = None) -> int:
    """Delete the staff data of each year whose time limit is over (spec 003628).

    The documents of the feature of these years go with their data.

    Returns:
        The number of employments with deleted data.
    """
    today = (now or datetime.now(UTC)).astimezone(_zone()).date()
    async with _sessionmaker(ctx)() as session:
        if await session.get(StaffSettings, 1) is None and not (
            await session.scalar(select(StaffEmployment.id).limit(1))
        ):
            return 0
        settings = await stored_settings(session)
        year = last_purged_year(today, settings.retention_years)
        rows = (
            await session.scalars(
                select(StaffEmployment).order_by(StaffEmployment.id).with_for_update()
            )
        ).all()
        results = [await _purge_employment(session, row, settings, year) for row in rows]
        await session.commit()
    purged = [done for done, _keys in results]
    await drop_keys(ctx.get("object_storage"), [key for _done, keys in results for key in keys])
    if any(purged):
        logger.info("purged the staff data of %d employments up to %d", sum(purged), year)
    return sum(purged)


async def make_staff_documents(ctx: dict[str, Any]) -> int:
    """Render the marked documents of the feature (spec 003612, 003624).

    An approval and a sign-off stand when the document service does not answer; this
    job makes their documents later. Without a configured service it does nothing.

    Returns:
        The number of the rows that lost their mark.
    """
    printer = ctx.get("document_printer")
    if printer is None:
        return 0
    settings: Settings = ctx["settings"]
    async with _sessionmaker(ctx)() as session:
        store = DocumentStore(
            session, storage=ctx.get("object_storage"), printer=printer, settings=settings
        )
        done = await make_pending(StaffDocuments(store, settings.local_timezone))
        await session.commit()
        return done
