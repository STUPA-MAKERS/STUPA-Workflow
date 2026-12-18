"""Routes of the settings of the feature Personal (spec 003636).

Every route answers 404 to a person without ``org.admin.staff.manage``. The routes
hold no data of an employee.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response, status

from app.deps import DbSession, SettingsDep, require_principal
from app.modules.auth.principal import Principal
from app.modules.staff.router import no_agent_token
from app.modules.staff.schemas import (
    FreeDayIn,
    FreeDayOut,
    KindIn,
    KindOut,
    SettingsIn,
    SettingsOut,
)
from app.modules.staff.setup import StaffSetup

router = APIRouter(prefix="/admin/staff", tags=["staff"], dependencies=[Depends(no_agent_token)])

_ERRORS: dict[int | str, dict[str, object]] = {
    code: {"description": "problem+json"} for code in (401, 404, 409, 422)
}


def get_staff_setup(
    db: DbSession,
    settings: SettingsDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> StaffSetup:
    """Build the service of the settings; 404 without ``org.admin.staff.manage``."""
    today = datetime.now(ZoneInfo(settings.local_timezone)).date()
    return StaffSetup(db, principal, today=today)


SetupDep = Annotated[StaffSetup, Depends(get_staff_setup)]


@router.get("/settings", response_model=SettingsOut, responses=_ERRORS)
async def get_settings(db: DbSession, setup: SetupDep) -> SettingsOut:
    """Return the settings of the feature."""
    out = await setup.get()
    await db.commit()
    return out


@router.put("/settings", response_model=SettingsOut, responses=_ERRORS)
async def put_settings(db: DbSession, setup: SetupDep, body: SettingsIn) -> SettingsOut:
    """Store the settings; a new region fills the list of free days (spec 003608)."""
    out = await setup.put(body)
    await db.commit()
    return out


@router.get("/kinds", response_model=list[KindOut], responses=_ERRORS)
async def list_kinds(db: DbSession, setup: SetupDep) -> list[KindOut]:
    """List every absence kind (spec 003610)."""
    out = await setup.kinds()
    await db.commit()
    return out


@router.post("/kinds", response_model=KindOut, status_code=201, responses=_ERRORS)
async def add_kind(db: DbSession, setup: SetupDep, body: KindIn) -> KindOut:
    """Add an absence kind."""
    out = await setup.add_kind(body)
    await db.commit()
    return out


@router.put("/kinds/{kind_id}", response_model=KindOut, responses=_ERRORS)
async def update_kind(db: DbSession, setup: SetupDep, kind_id: UUID, body: KindIn) -> KindOut:
    """Change an absence kind."""
    out = await setup.update_kind(kind_id, body)
    await db.commit()
    return out


@router.delete("/kinds/{kind_id}", status_code=204, responses=_ERRORS)
async def delete_kind(db: DbSession, setup: SetupDep, kind_id: UUID) -> Response:
    """Delete an absence kind that no absence uses."""
    await setup.delete_kind(kind_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/free-days", response_model=list[FreeDayOut], responses=_ERRORS)
async def list_free_days(
    setup: SetupDep, year: Annotated[int, Query(ge=2000, le=2100)]
) -> list[FreeDayOut]:
    """List the free days of a year (spec 003608)."""
    return await setup.free_days(year)


@router.post("/free-days", response_model=FreeDayOut, status_code=201, responses=_ERRORS)
async def add_free_day(db: DbSession, setup: SetupDep, body: FreeDayIn) -> FreeDayOut:
    """Add a free day."""
    out = await setup.add_free_day(body)
    await db.commit()
    return out


@router.put("/free-days/{day_id}", response_model=FreeDayOut, responses=_ERRORS)
async def update_free_day(
    db: DbSession, setup: SetupDep, day_id: UUID, body: FreeDayIn
) -> FreeDayOut:
    """Change a free day."""
    out = await setup.update_free_day(day_id, body)
    await db.commit()
    return out


@router.delete("/free-days/{day_id}", status_code=204, responses=_ERRORS)
async def delete_free_day(db: DbSession, setup: SetupDep, day_id: UUID) -> Response:
    """Delete a free day."""
    await setup.delete_free_day(day_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
