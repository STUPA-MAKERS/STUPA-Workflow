"""The feature Personal on a real Postgres.

(spec 003601, 003602) who reads what and the 404 for each other person. (spec 003603)
nobody decides on the own data. (spec 003605, 003606, 003607) time entries, the clock
and the sums. (spec 003608) the list of free days and the preset of a region.
(spec 003610) the kinds. (spec 003611, 003612, 003613, 003614, 003615) the absences
and the requests.
(spec 003619, 003620, 003621) the months. (spec 003626) the Kalender. (spec 003636) the settings.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.calendar.entries import absence_entry
from app.modules.staff.absences import AbsenceService
from app.modules.staff.access import APPROVE, MANAGE, OWN_MARK, SETTINGS, VIEW
from app.modules.staff.calendar import absences_between
from app.modules.staff.models import StaffAbsenceKind
from app.modules.staff.schemas import (
    AbsenceIn,
    EmploymentCreate,
    EmploymentUpdate,
    EntryIn,
    FreeDayIn,
    KindIn,
    SettingsIn,
    ValueSetIn,
)
from app.modules.staff.service import StaffService
from app.modules.staff.setup import StaffSetup
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError, ValidationProblem
from tests._support import teams_db

pytestmark = pytest.mark.integration

#: A Wednesday. The employment starts on 1 January 2026 with 8 hours from Monday to Friday.
NOW = datetime(2026, 6, 10, 10, 0, tzinfo=UTC)
ZONE = "Europe/Berlin"
WEEK = [480, 480, 480, 480, 480, 0, 0]


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    async with async_sessionmaker(eng, expire_on_commit=False)() as db:
        yield db
    await eng.dispose()


async def _account(db: AsyncSession, name: str, *permissions: str) -> Principal:
    """Make an account; ``permissions`` come from a role of the root team."""
    row = PrincipalRow(sub=f"{name}-{uuid.uuid4().hex[:8]}", display_name=name)
    db.add(row)
    await db.flush()
    if permissions:
        await teams_db.give_root_role(db, row.id, f"role-{name}", permissions)
    return Principal(sub=row.sub, permissions=set(permissions), account_id=row.id)


def _staff(db: AsyncSession, who: Principal, now: datetime = NOW) -> StaffService:
    return StaffService(db, who, now=now, timezone=ZONE)


def _absences(db: AsyncSession, who: Principal, now: datetime = NOW) -> AbsenceService:
    return AbsenceService(_staff(db, who, now))


async def _employ(db: AsyncSession, manager: Principal, who: Principal) -> uuid.UUID:
    assert who.account_id is not None
    body = EmploymentCreate(
        principalId=who.account_id,
        startsOn=date(2026, 1, 1),
        values=ValueSetIn(validFrom=date(2026, 1, 1), sollMinutes=WEEK, vacationDays=Decimal(30)),
    )
    return (await _staff(db, manager).create_employment(body)).id


async def _kind(db: AsyncSession, effect: str) -> uuid.UUID:
    kind = await db.scalar(select(StaffAbsenceKind).where(StaffAbsenceKind.effect == effect))
    assert kind is not None
    return kind.id


class World:
    """A manager, an approver, an employee and the employment of the employee."""

    manager: Principal
    approver: Principal
    employee: Principal
    employment: uuid.UUID


@pytest.fixture
async def world(session: AsyncSession) -> World:
    w = World()
    w.manager = await _account(session, "manager", MANAGE)
    w.approver = await _account(session, "approver", APPROVE)
    w.employee = await _account(session, "employee")
    w.employment = await _employ(session, w.manager, w.employee)
    return w


def _span(kind: uuid.UUID, first: date, last: date, **more: object) -> AbsenceIn:
    return AbsenceIn.model_validate({"kindId": kind, "firstDay": first, "lastDay": last, **more})


async def test_a_person_outside_gets_404_and_the_employee_reads_only_the_own(
    session: AsyncSession, world: World
) -> None:
    stranger = await _account(session, "stranger")
    with pytest.raises(NotFoundError):
        await _staff(session, stranger).me()
    other = await _account(session, "other")
    other_id = await _employ(session, world.manager, other)
    with pytest.raises(NotFoundError):
        await _staff(session, world.employee).detail(other_id)
    assert (await _staff(session, world.employee).detail(world.employment)).id == world.employment
    with pytest.raises(NotFoundError):
        await _staff(session, world.employee).employments()
    assert len(await _staff(session, world.manager).employments()) == 2


async def test_the_people_search_finds_only_accounts_without_an_employment(
    session: AsyncSession, world: World
) -> None:
    await _account(session, "newcomer")
    found = await _staff(session, world.manager).people("newc")
    assert [p.name for p in found] == ["newcomer"]
    assert await _staff(session, world.manager).people("employee") == []
    assert await _staff(session, world.manager).people("n") == []
    with pytest.raises(NotFoundError):
        await _staff(session, world.employee).people("newc")


async def test_a_second_employment_of_an_account_gets_409(
    session: AsyncSession, world: World
) -> None:
    with pytest.raises(ConflictError) as raised:
        await _employ(session, world.manager, world.employee)
    assert raised.value.code == "staff_employment_exists"


async def test_time_entries_give_the_sums_and_the_mark_of_a_missing_break(
    session: AsyncSession, world: World
) -> None:
    staff = _staff(session, world.employee)
    await staff.add_entry(
        world.employment,
        EntryIn(
            beginsAt=datetime(2026, 6, 8, 6, 0, tzinfo=UTC),
            endsAt=datetime(2026, 6, 8, 13, 20, tzinfo=UTC),
            breakMinutes=20,
        ),
    )
    month = await staff.month(world.employment, 2026, 6)
    day = next(d for d in month.days if d.day == date(2026, 6, 8))
    assert (day.soll, day.ist) == (480, 420)
    assert "missing_break" in day.marks
    # The approver reads the sums of the month, but no single entry (spec 003602).
    seen = await _staff(session, world.approver).month(world.employment, 2026, 6)
    assert all(not d.entries for d in seen.days)
    assert next(d for d in seen.days if d.day == date(2026, 6, 8)).ist == 420


async def test_an_overlapping_entry_is_refused(session: AsyncSession, world: World) -> None:
    staff = _staff(session, world.employee)
    body = EntryIn(
        beginsAt=datetime(2026, 6, 8, 6, 0, tzinfo=UTC),
        endsAt=datetime(2026, 6, 8, 10, 0, tzinfo=UTC),
    )
    await staff.add_entry(world.employment, body)
    with pytest.raises((ConflictError, ValidationProblem)):
        await staff.add_entry(world.employment, body)


async def test_the_clock_starts_and_ends_an_entry(session: AsyncSession, world: World) -> None:
    opened = await _staff(session, world.employee).clock_in()
    assert opened.ends_at is None
    with pytest.raises(ConflictError):
        await _staff(session, world.employee).clock_in()
    later = datetime(2026, 6, 10, 14, 0, tzinfo=UTC)
    closed = await _staff(session, world.employee, later).clock_out()
    assert closed.ends_at == later


async def test_a_request_books_only_after_its_approval(session: AsyncSession, world: World) -> None:
    await _staff(session, world.employee).settings()
    vacation = await _kind(session, "vacation")
    own = _absences(session, world.employee)
    body = _span(vacation, date(2026, 7, 6), date(2026, 7, 7))
    preview = await own.preview(world.employment, body)
    assert (preview.work_days, preview.vacation_after) == (Decimal(2), Decimal(28))
    request = await own.create(world.employment, body)
    assert request.state == "requested"
    assert request.sender is None
    left = (await _staff(session, world.employee).detail(world.employment)).balances
    assert left.vacation.remaining == Decimal(30)

    with pytest.raises(ForbiddenError):
        await own.approve(request.id)
    with pytest.raises(ValidationProblem):
        await _absences(session, world.approver).reject(request.id, "")
    approved = await _absences(session, world.approver).approve(request.id)
    assert approved.state == "approved"
    assert approved.kind is not None
    left = (await _staff(session, world.employee).detail(world.employment)).balances
    assert left.vacation.remaining == Decimal(28)
    with pytest.raises(ConflictError) as raised:
        await _absences(session, world.approver).approve(request.id)
    assert raised.value.code == "staff_request_closed"


async def test_an_absence_with_half_a_day_counts_the_work_days(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    vacation = await _kind(session, "vacation")
    body = _span(vacation, date(2026, 7, 9), date(2026, 7, 14), firstHalf=True)
    preview = await _absences(session, world.employee).preview(world.employment, body)
    assert preview.work_days == Decimal("3.5")


async def test_nobody_decides_on_the_own_request(session: AsyncSession, world: World) -> None:
    both = await _account(session, "both", APPROVE)
    employment = await _employ(session, world.manager, both)
    await _staff(session, both).settings()
    vacation = await _kind(session, "vacation")
    request = await _absences(session, both).create(
        employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 6))
    )
    with pytest.raises(ForbiddenError) as raised:
        await _absences(session, both).approve(request.id)
    assert raised.value.code == "own_staff_decision"


async def test_without_another_approver_the_request_stays_open_with_a_mark(
    session: AsyncSession,
) -> None:
    manager = await _account(session, "manager", MANAGE)
    only = await _account(session, "only", APPROVE)
    employment = await _employ(session, manager, only)
    await _staff(session, only).settings()
    request = await _absences(session, only).create(
        employment, _span(await _kind(session, "vacation"), date(2026, 7, 6), date(2026, 7, 6))
    )
    assert request.no_approver is True
    assert request.state == "requested"


async def test_a_manager_sends_a_request_for_a_different_employee(
    session: AsyncSession, world: World
) -> None:
    """(spec 003612) The request is open, shows the sender and books nothing."""
    sender = await _account(session, "sender", MANAGE, APPROVE)
    await _staff(session, sender).settings()
    vacation = await _kind(session, "vacation")
    request = await _absences(session, sender).create(
        world.employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 7))
    )
    assert request.state == "requested"
    assert request.sender == "sender"
    left = (await _staff(session, world.employee).detail(world.employment)).balances
    assert left.vacation.remaining == Decimal(30)
    with pytest.raises(ForbiddenError) as raised:
        await _absences(session, sender).approve(request.id)
    assert raised.value.code == "own_staff_decision"
    approvals = await _absences(session, sender).approvals()
    assert request.id not in {r.id for r in approvals.requests}
    withdrawn = await _absences(session, sender).withdraw(request.id)
    assert withdrawn.state == "withdrawn"


async def test_a_request_beyond_the_balance_gets_the_mark(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    time_off = await _kind(session, "time_off")
    request = await _absences(session, world.employee).create(
        world.employment, _span(time_off, date(2026, 7, 6), date(2026, 7, 6))
    )
    assert request.over_balance is True
    listed = await _absences(session, world.approver).approvals()
    assert [r.over_balance for r in listed.requests] == [True]


async def test_only_a_manager_enters_a_kind_without_a_decision(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    sickness = await _kind(session, "ist_equals_soll")
    body = _span(sickness, date(2026, 6, 1), date(2026, 6, 2), remark="note", certificate=True)
    with pytest.raises(ForbiddenError):
        await _absences(session, world.employee).create(world.employment, body)
    entered = await _absences(session, world.manager).create(world.employment, body)
    assert (entered.state, entered.remark, entered.certificate) == ("approved", "note", True)
    # The employee reads the own absence, but not the remark (spec 003615).
    own = await _absences(session, world.employee).get(entered.id)
    assert own.kind is not None
    assert own.remark is None
    # The approver reads the span without the kind (spec 003602).
    seen = await _absences(session, world.approver).get(entered.id)
    assert (seen.kind, seen.kind_id, seen.remark, seen.certificate) == (None, None, None, None)
    month = await _staff(session, world.employee).month(world.employment, 2026, 6)
    assert next(d for d in month.days if d.day == date(2026, 6, 1)).ist == 480


async def test_a_certificate_gives_the_vacation_days_back(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    vacation = await _kind(session, "vacation")
    sickness = await _kind(session, "ist_equals_soll")
    request = await _absences(session, world.employee).create(
        world.employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 10))
    )
    await _absences(session, world.approver).approve(request.id)
    manager = _absences(session, world.manager)
    with pytest.raises(ConflictError) as raised:
        await manager.create(world.employment, _span(sickness, date(2026, 7, 7), date(2026, 7, 8)))
    assert raised.value.code == "staff_absence_overlap"
    await manager.create(
        world.employment, _span(sickness, date(2026, 7, 7), date(2026, 7, 8), certificate=True)
    )
    left = (await _staff(session, world.employee).detail(world.employment)).balances
    assert left.vacation.remaining == Decimal(27)
    assert (await manager.get(request.id)).returned_days == Decimal(2)


async def test_the_employee_cancels_only_before_the_first_day(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    vacation = await _kind(session, "vacation")
    request = await _absences(session, world.employee).create(
        world.employment, _span(vacation, date(2026, 6, 10), date(2026, 6, 11))
    )
    await _absences(session, world.approver).approve(request.id)
    with pytest.raises(ForbiddenError):
        await _absences(session, world.employee).cancel(request.id, None)
    before = datetime(2026, 6, 9, 10, 0, tzinfo=UTC)
    cancelled = await _absences(session, world.employee, before).cancel(request.id, None)
    assert cancelled.state == "cancelled"
    left = (await _staff(session, world.employee).detail(world.employment)).balances
    assert left.vacation.remaining == Decimal(30)


async def test_a_holder_of_the_view_key_reads_only_name_and_span(
    session: AsyncSession, world: World
) -> None:
    await _staff(session, world.employee).settings()
    sickness = await _kind(session, "ist_equals_soll")
    await _absences(session, world.manager).create(
        world.employment, _span(sickness, date(2026, 6, 1), date(2026, 6, 2))
    )
    viewer = await _account(session, "viewer", VIEW)
    rows = await _absences(session, viewer).absent(date(2026, 6, 1), date(2026, 6, 30))
    assert [(r.name, r.first_day, r.last_day) for r in rows] == [
        ("employee", date(2026, 6, 1), date(2026, 6, 2))
    ]
    assert not {"kind", "kindId", "remark"} & set(rows[0].model_dump(by_alias=True))
    with pytest.raises(NotFoundError):
        await _absences(session, viewer).of_year(world.employment, 2026)
    with pytest.raises(NotFoundError):
        await _absences(session, world.employee).absent(date(2026, 6, 1), date(2026, 6, 30))


async def test_the_calendar_shows_an_absence_only_as_absent(
    session: AsyncSession, world: World
) -> None:
    """(spec 003626): the name and the span, the own ones for the employee, else none."""
    await _staff(session, world.employee).settings()
    sickness = await _kind(session, "ist_equals_soll")
    await _absences(session, world.manager).create(
        world.employment, _span(sickness, date(2026, 6, 1), date(2026, 6, 2))
    )
    viewer = await _account(session, "viewer", VIEW)
    outside = await _account(session, "outside")
    span = {"start": date(2026, 6, 1), "end": date(2026, 6, 30)}
    wide = await absences_between(session, viewer, **span, only_mine=False)
    assert [(a.name, a.first_day, a.last_day, a.mine) for a in wide] == [
        ("employee", date(2026, 6, 1), date(2026, 6, 2), False)
    ]
    assert absence_entry(wide[0]).model_dump(exclude_none=True, exclude_defaults=True) == {
        "kind": "absence",
        "id": wide[0].id,
        "title": "employee",
        "starts_on": date(2026, 6, 1),
        "ends_on": date(2026, 6, 2),
    }
    own = await absences_between(session, world.employee, **span, only_mine=False)
    assert [a.mine for a in own] == [True]
    assert await absences_between(session, viewer, **span, only_mine=True) == []
    assert await absences_between(session, outside, **span, only_mine=False) == []
    later = {"start": date(2026, 7, 1), "end": date(2026, 7, 31)}
    assert await absences_between(session, viewer, **later, only_mine=False) == []


async def test_a_month_is_closed_signed_off_and_locked(session: AsyncSession, world: World) -> None:
    staff = _staff(session, world.employee)
    assert (await staff.close_month(world.employment, 2026, 5)).state == "closed"
    late = EntryIn(
        beginsAt=datetime(2026, 5, 4, 6, 0, tzinfo=UTC),
        endsAt=datetime(2026, 5, 4, 10, 0, tzinfo=UTC),
    )
    with pytest.raises(ConflictError) as raised:
        await staff.add_entry(world.employment, late)
    assert raised.value.code == "staff_month_locked"
    with pytest.raises((ForbiddenError, NotFoundError)):
        await _staff(session, world.manager).sign_off_month(world.employment, 2026, 5)
    returned = await _staff(session, world.approver).return_month(
        world.employment, 2026, 5, "check 4 May"
    )
    assert returned.state == "open"
    await staff.add_entry(world.employment, late)
    await staff.close_month(world.employment, 2026, 5)
    signed = await _staff(session, world.approver).sign_off_month(world.employment, 2026, 5)
    assert signed.state == "signed_off"
    # A correction of a signed-off month needs a manager and a reason (spec 003621).
    fix = EntryIn(
        beginsAt=datetime(2026, 5, 5, 6, 0, tzinfo=UTC),
        endsAt=datetime(2026, 5, 5, 10, 0, tzinfo=UTC),
    )
    with pytest.raises(ValidationProblem):
        await _staff(session, world.manager).add_entry(world.employment, fix)
    with_reason = fix.model_copy(update={"reason": "forgotten"})
    await _staff(session, world.manager).add_entry(world.employment, with_reason)


async def test_a_token_without_the_mark_has_no_own_data(
    session: AsyncSession, world: World
) -> None:
    """(spec 003631) A token acts on the own data only with the scope of the feature."""
    capped = Principal(
        sub=world.employee.sub,
        account_id=world.employee.account_id,
        scope_permissions=frozenset({"org.application.view"}),
    )
    with pytest.raises(NotFoundError):
        await _staff(session, capped).me()
    marked = Principal(
        sub=world.employee.sub,
        account_id=world.employee.account_id,
        scope_permissions=frozenset({OWN_MARK}),
    )
    assert (await _staff(session, marked).me()).employment is not None


async def test_the_settings_open_only_with_the_settings_key(
    session: AsyncSession, world: World
) -> None:
    with pytest.raises(NotFoundError):
        StaffSetup(session, world.manager, today=NOW.date())
    admin = await _account(session, "admin", SETTINGS)
    with pytest.raises(NotFoundError):
        await _staff(session, admin).me()
    setup = StaffSetup(session, admin, today=NOW.date())
    got = await setup.get()
    assert (got.first_work, got.first_break, got.second_work, got.second_break) == (
        360,
        30,
        540,
        45,
    )
    assert (got.day_work, got.retention_years, got.region) == (600, 2, None)
    kinds = await setup.kinds()
    assert [(k.name, k.effect, k.needs_decision) for k in kinds] == [
        ("Urlaub", "vacation", True),
        ("Zeitausgleich", "time_off", True),
        ("Krankheit", "ist_equals_soll", False),
    ]


def _settings(**changes: object) -> SettingsIn:
    base: dict[str, object] = {
        "firstWork": 360,
        "firstBreak": 30,
        "secondWork": 540,
        "secondBreak": 45,
        "dayWork": 600,
        "retentionYears": 2,
    }
    return SettingsIn.model_validate({**base, **changes})


async def test_a_region_fills_the_list_and_a_deleted_date_stays_away(
    session: AsyncSession, world: World
) -> None:
    admin = await _account(session, "admin", SETTINGS)
    setup = StaffSetup(session, admin, today=NOW.date())
    await setup.put(_settings(region="DE-BW"))
    days = {d.on_date: d for d in await setup.free_days(2026)}
    assert date(2026, 1, 6) in days
    assert days[date(2026, 6, 4)].name == "Fronleichnam"
    assert date(2027, 1, 6) in {d.on_date for d in await setup.free_days(2027)}
    await setup.delete_free_day(days[date(2026, 1, 6)].id)
    await setup.put(_settings(region="DE-BY"))
    await setup.put(_settings(region="DE-BW"))
    assert date(2026, 1, 6) not in {d.on_date for d in await setup.free_days(2026)}
    month = await _staff(session, world.employee).month(world.employment, 2026, 1)
    assert next(d for d in month.days if d.day == date(2026, 1, 6)).soll == 480
    assert next(d for d in month.days if d.day == date(2026, 1, 1)).soll == 0
    await setup.add_free_day(FreeDayIn.model_validate({"date": date(2026, 12, 24), "half": True}))
    december = await _staff(session, world.employee).month(world.employment, 2026, 12)
    assert next(d for d in december.days if d.day == date(2026, 12, 24)).soll == 240
    with pytest.raises(ValidationProblem):
        await setup.put(_settings(region="XX"))


async def test_a_changed_limit_changes_the_mark(session: AsyncSession, world: World) -> None:
    admin = await _account(session, "admin", SETTINGS)
    await StaffSetup(session, admin, today=NOW.date()).put(
        _settings(firstWork=480, hints={"missing_break": "Pause fehlt"})
    )
    staff = _staff(session, world.employee)
    await staff.add_entry(
        world.employment,
        EntryIn(
            beginsAt=datetime(2026, 6, 8, 6, 0, tzinfo=UTC),
            endsAt=datetime(2026, 6, 8, 13, 20, tzinfo=UTC),
            breakMinutes=20,
        ),
    )
    month = await staff.month(world.employment, 2026, 6)
    assert not next(d for d in month.days if d.day == date(2026, 6, 8)).marks
    assert (await staff.settings()).hints == {"missing_break": "Pause fehlt"}


async def test_a_kind_in_use_is_not_deleted_and_a_none_kind_changes_no_balance(
    session: AsyncSession, world: World
) -> None:
    admin = await _account(session, "admin", SETTINGS)
    setup = StaffSetup(session, admin, today=NOW.date())
    kind = await setup.add_kind(
        KindIn.model_validate({"name": "Fortbildung", "effect": "none", "needsDecision": False})
    )
    before = (await _staff(session, world.manager).detail(world.employment)).balances
    await _absences(session, world.manager).create(
        world.employment, _span(kind.id, date(2026, 6, 1), date(2026, 6, 2))
    )
    after = (await _staff(session, world.manager).detail(world.employment)).balances
    assert after.vacation.remaining == before.vacation.remaining
    with pytest.raises(ConflictError) as raised:
        await setup.delete_kind(kind.id)
    assert raised.value.code == "staff_kind_in_use"
    unused = await setup.add_kind(
        KindIn.model_validate({"name": "Frei", "effect": "none", "needsDecision": True})
    )
    await setup.delete_kind(unused.id)
    off = await setup.update_kind(
        kind.id,
        KindIn.model_validate(
            {"name": "Schulung", "effect": "none", "needsDecision": False, "active": False}
        ),
    )
    assert (off.name, off.active) == ("Schulung", False)


async def test_each_step_puts_its_mail_into_the_outbox_without_the_kind(
    session: AsyncSession, world: World
) -> None:
    """(spec 003622) The approvers get the request, the employee gets the decision."""
    from app.modules.notifications.texts.staff import (
        ABSENCE_CHANGED_KEY,
        MONTH_CLOSED_KEY,
        REQUEST_APPROVED_KEY,
        REQUEST_MADE_KEY,
        STAFF_MAILS,
    )
    from app.modules.staff.mails import recipients_of

    second = await _account(session, "second", APPROVE)
    own = _absences(session, world.employee)
    await own.staff.settings()
    vacation = await _kind(session, "vacation")
    request = await own.create(
        world.employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 7))
    )
    (made,) = own.staff.outbox
    assert made.key == REQUEST_MADE_KEY
    assert made.context == {"firstDay": "06.07.2026", "lastDay": "07.07.2026"}
    assert await recipients_of(session, made) == {
        world.approver.account_id,
        second.account_id,
    }

    deciding = _absences(session, world.approver)
    await deciding.approve(request.id)
    (approved,) = deciding.staff.outbox
    assert approved.key == REQUEST_APPROVED_KEY
    assert await recipients_of(session, approved) == {world.employee.account_id}

    # A request that a different person sends also goes to the employee (spec 003612).
    sending = _absences(session, world.manager)
    await sending.create(world.employment, _span(vacation, date(2026, 8, 3), date(2026, 8, 3)))
    (sent,) = sending.staff.outbox
    assert world.employee.account_id in await recipients_of(session, sent)

    entering = _absences(session, world.manager)
    sickness = await _kind(session, "ist_equals_soll")
    await entering.create(world.employment, _span(sickness, date(2026, 6, 1), date(2026, 6, 1)))
    assert [m.key for m in entering.staff.outbox] == [ABSENCE_CHANGED_KEY]

    closing = _staff(session, world.employee)
    await closing.close_month(world.employment, 2026, 5)
    (closed,) = closing.outbox
    assert (closed.key, closed.context) == (MONTH_CLOSED_KEY, {"month": "05/2026"})
    assert world.employee.account_id not in await recipients_of(session, closed)

    texts = " ".join(
        text
        for subject, body, _ in STAFF_MAILS.values()
        for text in (*subject.values(), *body.values())
    )
    assert not {"Urlaub", "Krankheit", "Zeitausgleich", "kind", "remark"} & set(texts.split())


def _worker_ctx(migrated: tuple[str, str]) -> tuple[dict[str, object], object]:
    eng = create_async_engine(migrated[1])
    return {"staff_sessionmaker": async_sessionmaker(eng, expire_on_commit=False)}, eng


async def test_the_worker_ends_an_open_entry_at_2359(
    session: AsyncSession, world: World, migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003606) The entry of the day before ends at 23:59 and the day has the mark."""
    from worker import staff as jobs

    async def on(*_: object) -> bool:
        return True

    monkeypatch.setattr(jobs, "job_feature_on", on)
    await _staff(session, world.employee).clock_in()
    await session.commit()
    ctx, eng = _worker_ctx(migrated)
    assert await jobs.end_open_staff_entries(ctx, NOW) == 0
    next_day = datetime(2026, 6, 11, 3, 5, tzinfo=UTC)
    assert await jobs.end_open_staff_entries(ctx, next_day) == 1
    await eng.dispose()  # type: ignore[attr-defined]
    session.expire_all()
    month = await _staff(session, world.employee, next_day).month(world.employment, 2026, 6)
    day = next(d for d in month.days if d.day == date(2026, 6, 10))
    assert "auto_end" in day.marks
    assert day.entries[0].ends_at == datetime(2026, 6, 10, 21, 59, tzinfo=UTC)


async def test_the_worker_fills_the_next_year_once(
    session: AsyncSession, migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from worker import staff as jobs

    async def on(*_: object) -> bool:
        return True

    monkeypatch.setattr(jobs, "job_feature_on", on)
    admin = await _account(session, "admin", SETTINGS)
    await StaffSetup(session, admin, today=NOW.date()).put(_settings(region="DE-BW"))
    await session.commit()
    ctx, eng = _worker_ctx(migrated)
    assert await jobs.fill_staff_free_days(ctx, datetime(2027, 10, 1, tzinfo=UTC)) == 0
    assert await jobs.fill_staff_free_days(ctx, datetime(2027, 11, 5, tzinfo=UTC)) == 12
    assert await jobs.fill_staff_free_days(ctx, datetime(2027, 11, 6, tzinfo=UTC)) == 0
    await eng.dispose()  # type: ignore[attr-defined]


async def test_the_worker_deletes_old_data_and_keeps_the_balances(
    session: AsyncSession, world: World, migrated: tuple[str, str]
) -> None:
    """(spec 003628) At the start of 2029 with the limit 2, the data of 2026 goes."""
    from worker import staff as jobs

    staff = _staff(session, world.employee)
    await staff.settings()
    await staff.add_entry(
        world.employment,
        EntryIn(
            beginsAt=datetime(2026, 6, 8, 6, 0, tzinfo=UTC),
            endsAt=datetime(2026, 6, 8, 16, 0, tzinfo=UTC),
        ),
    )
    request = await _absences(session, world.employee).create(
        world.employment,
        _span(await _kind(session, "vacation"), date(2026, 7, 6), date(2026, 7, 7)),
    )
    await _absences(session, world.approver).approve(request.id)
    before = await staff.ledger(await staff._get(world.employment))
    credit = before.credit(date(2026, 12, 31))
    await session.commit()
    ctx, eng = _worker_ctx(migrated)
    assert await jobs.purge_staff_data(ctx, datetime(2028, 12, 31, 12, tzinfo=UTC)) == 0
    assert await jobs.purge_staff_data(ctx, datetime(2029, 1, 2, tzinfo=UTC)) == 1
    assert await jobs.purge_staff_data(ctx, datetime(2029, 1, 3, tzinfo=UTC)) == 0
    await eng.dispose()  # type: ignore[attr-defined]
    session.expire_all()
    later = _staff(session, world.employee, datetime(2029, 1, 2, tzinfo=UTC))
    after = await later.ledger(await later._get(world.employment))
    assert not after.entries
    assert not after.absences
    (start,) = after.starts
    assert (start.on_date, start.credit_minutes) == (date(2027, 1, 1), credit)
    # 30 days of 2026 less 2 used, plus the 30 days of 2027.
    assert start.vacation_days == Decimal(58)
    assert after.vacation(2027).remaining == Decimal(58)


async def test_the_export_holds_the_staff_data_and_an_erasure_waits_for_the_time_limit(
    session: AsyncSession, world: World, migrated: tuple[str, str]
) -> None:
    """(spec 003634) The Auskunft has the entries; the months stay until the worker run."""
    from io import BytesIO

    from openpyxl import load_workbook

    from app.modules.privacy.service import (
        AuskunftService,
        PrincipalService,
        build_auskunft_workbook,
    )
    from app.modules.staff.models import StaffEmployment, StaffMonth
    from app.modules.staff.privacy import staff_kept
    from worker import staff as jobs

    assert world.employee.account_id is not None
    person = await session.get(PrincipalRow, world.employee.account_id)
    assert person is not None
    email = f"{person.sub}@example.org"
    person.email = email
    staff = _staff(session, world.employee)
    await staff.settings()
    await staff.add_entry(
        world.employment,
        EntryIn(
            beginsAt=datetime(2026, 5, 4, 6, 0, tzinfo=UTC),
            endsAt=datetime(2026, 5, 4, 14, 30, tzinfo=UTC),
            breakMinutes=30,
            remark="Inventur",
        ),
    )
    sickness = await _kind(session, "ist_equals_soll")
    await _absences(session, world.manager).create(
        world.employment, _span(sickness, date(2026, 5, 5), date(2026, 5, 6), remark="Attest")
    )
    await staff.close_month(world.employment, 2026, 5)
    await session.flush()

    data = await AuskunftService(session).collect(email)
    assert [row["remark"] for row in data["staff"]["entries"]] == ["Inventur"]
    assert [(row["remark"], row["state"]) for row in data["staff"]["absences"]] == [
        ("Attest", "approved")
    ]
    assert [(row["year"], row["month"]) for row in data["staff"]["months"]] == [(2026, 5)]
    book = load_workbook(BytesIO(build_auskunft_workbook(**data)))
    assert book["Arbeitszeiten"].cell(row=2, column=5).value == "Inventur"
    assert book["Abwesenheiten"].cell(row=2, column=6).value == "Attest"

    await PrincipalService(session).erase(person.id, actor=world.manager.sub, commit=False)
    kept = await staff_kept(session, person.id)
    assert kept is not None
    assert (kept.employment_id, kept.last_year) == (world.employment, 2026)
    assert kept.deleted_on == date(2029, 1, 1)
    await session.commit()
    session.expire_all()
    assert (await session.scalars(select(StaffMonth))).all()
    rows = await _absences(session, world.manager).absent(date(2026, 5, 1), date(2026, 5, 31))
    assert [row.name for row in rows] == [""]

    ctx, eng = _worker_ctx(migrated)
    assert await jobs.purge_staff_data(ctx, datetime(2028, 12, 30, tzinfo=UTC)) == 0
    assert await jobs.purge_staff_data(ctx, datetime(2029, 1, 2, tzinfo=UTC)) == 1
    await eng.dispose()  # type: ignore[attr-defined]
    session.expire_all()
    assert not (await session.scalars(select(StaffMonth))).all()
    assert await session.get(StaffEmployment, world.employment) is None


async def test_an_approver_lists_the_employments_that_did_not_end(
    session: AsyncSession, world: World
) -> None:
    """(spec 003643) An approver chooses each employee; an ended one only a manager."""
    gone = await _account(session, "gone")
    gone_id = await _employ(session, world.manager, gone)
    await _staff(session, world.manager).update_employment(
        gone_id, EmploymentUpdate(startsOn=date(2026, 1, 1), endsOn=date(2026, 3, 31))
    )
    seen = await _staff(session, world.approver).employments()
    assert [e.id for e in seen] == [world.employment]
    assert {e.id for e in await _staff(session, world.manager).employments()} == {
        world.employment,
        gone_id,
    }


async def test_a_manager_reads_the_queue_and_a_request_names_the_balance_after_it(
    session: AsyncSession, world: World
) -> None:
    """(spec 003644) The queue shows to a manager, with the balance after each request."""
    await _staff(session, world.employee).settings()
    vacation = await _kind(session, "vacation")
    await _absences(session, world.employee).create(
        world.employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 7))
    )
    queue = await _absences(session, world.manager).approvals()
    assert [(r.vacation_after, r.credit_after) for r in queue.requests] == [(Decimal(28), None)]
    with pytest.raises(NotFoundError):
        await _absences(session, world.employee).approvals()


async def test_a_day_names_its_free_day_and_the_detail_lists_the_entitlements(
    session: AsyncSession, world: World
) -> None:
    """(spec 003637, 003646) The name of a free day and the entitlement of each year."""
    admin = await _account(session, "setup", SETTINGS)
    await StaffSetup(session, admin, today=NOW.date()).add_free_day(
        FreeDayIn.model_validate({"date": date(2026, 6, 4), "name": "Fronleichnam"})
    )
    month = await _staff(session, world.employee).month(world.employment, 2026, 6)
    names = {d.day: d.free_name for d in month.days if d.free_name}
    assert names == {date(2026, 6, 4): "Fronleichnam"}
    detail = await _staff(session, world.manager).detail(world.employment)
    assert [(e.year, e.days, e.proposal) for e in detail.entitlements] == [
        (2026, Decimal(30), False)
    ]
