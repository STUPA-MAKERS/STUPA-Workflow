"""The settings of the feature: limits, hints, kinds and free days (spec 003636).

Only a holder of ``org.admin.staff.manage`` reaches this service. It holds no data of
an employee. Every other person gets 404.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.principal import Principal
from app.modules.staff import rules
from app.modules.staff.access import SETTINGS, not_found
from app.modules.staff.holidays import REGIONS, holidays_of
from app.modules.staff.models import StaffAbsence, StaffAbsenceKind, StaffFreeDay, StaffSettings
from app.modules.staff.rows import put
from app.modules.staff.schemas import (
    FreeDayIn,
    FreeDayOut,
    KindIn,
    KindOut,
    SettingsIn,
    SettingsOut,
)
from app.modules.translations.service import TranslationService
from app.shared.errors import ConflictError, FieldError, ValidationProblem

#: The preset kinds of a new installation: text key, effect, needs a decision (spec 003610).
PRESET_KINDS: tuple[tuple[str, str, bool], ...] = (
    ("staff.kind.vacation", "vacation", True),
    ("staff.kind.timeOff", "time_off", True),
    ("staff.kind.sickness", "ist_equals_soll", False),
)
TARGET = "staff_settings"


def kind_order(kind: StaffAbsenceKind) -> tuple[object, ...]:
    """Return the sort key of a kind: by its creation, then by its effect and its name."""
    return (kind.created_at, list(rules.Effect).index(rules.Effect(kind.effect)), kind.name)


async def stored_settings(session: AsyncSession) -> StaffSettings:
    """Return the one row of the settings; the first read makes it with the preset kinds."""
    found = await session.get(StaffSettings, 1)
    row = found or StaffSettings(id=1, hints={}, preset_years=[])
    if found is None:
        session.add(row)
        texts = await TranslationService(session).default_texts("staff.kind.")
        session.add_all(
            StaffAbsenceKind(name=texts[key], effect=effect, needs_decision=decision)
            for key, effect, decision in PRESET_KINDS
        )
        await session.flush()
    return row


async def fill_preset(session: AsyncSession, settings: StaffSettings, year: int) -> int:
    """Add the public holidays of the region for ``year`` to the list (spec 003608).

    A date that the list has, or that a person deleted, is not added. The year goes
    into ``preset_years``, so the worker fills each year once.

    Returns:
        The count of the added entries.
    """
    if settings.region is None:
        return 0
    days = holidays_of(settings.region, year)
    known = set(
        (
            await session.scalars(
                select(StaffFreeDay.on_date).where(StaffFreeDay.on_date.in_([d for d, _ in days]))
            )
        ).all()
    )
    texts = await TranslationService(session).default_texts("staff.holiday.")
    new = [
        StaffFreeDay(on_date=day, name=texts[f"staff.holiday.{key}"])
        for day, key in days
        if day not in known
    ]
    session.add_all(new)
    put(settings, preset_years=sorted({*settings.preset_years, year}))
    await session.flush()
    return len(new)


@dataclass(frozen=True, slots=True)
class StaffSetup:
    """The settings of the feature for a holder of ``org.admin.staff.manage``.

    Attributes:
        session: The database session.
        principal: The caller.
        today: The current day in the local time zone.
    """

    session: AsyncSession
    principal: Principal
    today: date

    def __post_init__(self) -> None:
        """Refuse a caller without ``org.admin.staff.manage``.

        Raises:
            NotFoundError: The caller does not hold the key.
        """
        if not self.principal.has(SETTINGS):
            raise not_found()

    async def _audit(self, op: str, **data: object) -> None:
        await audit_record(
            self.session,
            actor=self.principal.sub,
            action=AuditAction.STAFF_SETTINGS,
            target_type=TARGET,
            target_id="1",
            data={"op": op, **data},
        )

    # -------------------------------------------------------------- settings

    @staticmethod
    def _out(row: StaffSettings) -> SettingsOut:
        return SettingsOut(
            region=row.region,
            regions=list(REGIONS),
            first_work=row.first_work,
            first_break=row.first_break,
            second_work=row.second_work,
            second_break=row.second_break,
            day_work=row.day_work,
            retention_years=row.retention_years,
            hints=dict(row.hints),
        )

    async def get(self) -> SettingsOut:
        """Return the settings."""
        return self._out(await stored_settings(self.session))

    async def put(self, body: SettingsIn) -> SettingsOut:
        """Store the settings; a new region fills the current and the next year."""
        if body.region is not None and body.region not in REGIONS:
            raise ValidationProblem(
                "Invalid data.", errors=[FieldError(field="region", msg="unknown region")]
            )
        row = await stored_settings(self.session)
        region_changed = body.region != row.region
        put(
            row,
            region=body.region,
            first_work=body.first_work,
            first_break=body.first_break,
            second_work=body.second_work,
            second_break=body.second_break,
            day_work=body.day_work,
            retention_years=body.retention_years,
            hints={case: text.strip() for case, text in body.hints.items() if text.strip()},
            preset_years=[] if region_changed else row.preset_years,
        )
        if region_changed:
            for year in (self.today.year, self.today.year + 1):
                await fill_preset(self.session, row, year)
        await self.session.flush()
        await self._audit("settings", region=row.region, retention_years=row.retention_years)
        return self._out(row)

    # ----------------------------------------------------------------- kinds

    async def kinds(self) -> list[KindOut]:
        """List every kind, also a kind that is switched off."""
        await stored_settings(self.session)
        rows = sorted((await self.session.scalars(select(StaffAbsenceKind))).all(), key=kind_order)
        return [KindOut.model_validate(k, from_attributes=True) for k in rows]

    async def _kind(self, kind_id: UUID) -> StaffAbsenceKind:
        kind = await self.session.get(StaffAbsenceKind, kind_id)
        if kind is None:
            raise not_found()
        return kind

    async def _used(self, kind_id: UUID) -> bool:
        return bool(
            await self.session.scalar(select(exists().where(StaffAbsence.kind_id == kind_id)))
        )

    async def add_kind(self, body: KindIn) -> KindOut:
        """Add a kind."""
        await stored_settings(self.session)
        kind = StaffAbsenceKind(
            name=body.name.strip(),
            effect=body.effect,
            needs_decision=body.needs_decision,
            active=body.active,
        )
        self.session.add(kind)
        await self.session.flush()
        await self._audit("kind_create", kind=str(kind.id))
        return KindOut.model_validate(kind, from_attributes=True)

    async def update_kind(self, kind_id: UUID, body: KindIn) -> KindOut:
        """Rename a kind or switch it off. A kind in use keeps its effect and its decision.

        Raises:
            ConflictError: The effect or the decision of a kind in use changes
                (``staff_kind_in_use``).
        """
        kind = await self._kind(kind_id)
        changes = body.effect != kind.effect or body.needs_decision != kind.needs_decision
        if changes and await self._used(kind.id):
            raise ConflictError("An absence uses the kind.", code="staff_kind_in_use")
        put(
            kind,
            name=body.name.strip(),
            effect=body.effect,
            needs_decision=body.needs_decision,
            active=body.active,
        )
        await self.session.flush()
        await self._audit("kind_update", kind=str(kind.id))
        return KindOut.model_validate(kind, from_attributes=True)

    async def delete_kind(self, kind_id: UUID) -> None:
        """Delete a kind that no absence uses (spec 003610).

        Raises:
            ConflictError: An absence uses the kind (``staff_kind_in_use``).
        """
        kind = await self._kind(kind_id)
        if await self._used(kind.id):
            raise ConflictError("An absence uses the kind.", code="staff_kind_in_use")
        await self._audit("kind_delete", kind=str(kind.id))
        await self.session.delete(kind)
        await self.session.flush()

    # ------------------------------------------------------------- free days

    async def free_days(self, year: int) -> list[FreeDayOut]:
        """List the free days of a year."""
        rows = (
            await self.session.scalars(
                select(StaffFreeDay)
                .where(
                    StaffFreeDay.on_date >= date(year, 1, 1),
                    StaffFreeDay.on_date <= date(year, 12, 31),
                    StaffFreeDay.removed.is_(False),
                )
                .order_by(StaffFreeDay.on_date)
            )
        ).all()
        return [FreeDayOut.model_validate(r, from_attributes=True) for r in rows]

    async def _on(self, day: date) -> StaffFreeDay | None:
        return await self.session.scalar(select(StaffFreeDay).where(StaffFreeDay.on_date == day))

    @staticmethod
    def _twice() -> ConflictError:
        return ConflictError("The list has this date.", code="staff_free_day_exists")

    async def add_free_day(self, body: FreeDayIn) -> FreeDayOut:
        """Add a free day. A date that a person deleted before comes back.

        Raises:
            ConflictError: The list has the date (``staff_free_day_exists``).
        """
        found = await self._on(body.on_date)
        if found is not None and not found.removed:
            raise self._twice()
        row = found or StaffFreeDay(on_date=body.on_date)
        self.session.add(put(row, name=body.name.strip(), half=body.half, removed=False))
        await self.session.flush()
        await self._audit("free_day_create", day=body.on_date.isoformat())
        return FreeDayOut.model_validate(row, from_attributes=True)

    async def _free_day(self, day_id: UUID) -> StaffFreeDay:
        row = await self.session.get(StaffFreeDay, day_id)
        if row is None or row.removed:
            raise not_found()
        return row

    async def update_free_day(self, day_id: UUID, body: FreeDayIn) -> FreeDayOut:
        """Change a free day, also an entry of the preset."""
        row = await self._free_day(day_id)
        if body.on_date != row.on_date:
            other = await self._on(body.on_date)
            if other is not None and not other.removed:
                raise self._twice()
            if other is not None:
                await self.session.delete(other)
                await self.session.flush()
        put(row, on_date=body.on_date, name=body.name.strip(), half=body.half)
        await self.session.flush()
        await self._audit("free_day_update", day=row.on_date.isoformat())
        return FreeDayOut.model_validate(row, from_attributes=True)

    async def delete_free_day(self, day_id: UUID) -> None:
        """Delete a free day. The row stays as removed, so the preset does not add it again."""
        row = await self._free_day(day_id)
        put(row, removed=True)
        await self.session.flush()
        await self._audit("free_day_delete", day=row.on_date.isoformat())
