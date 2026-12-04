"""Write the rules of the statute into the meeting settings row (spec 003285)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.meetings.models import MeetingSettings


async def set_statute_rules(session: AsyncSession, **values: Any) -> None:
    """Write ``values`` to the settings row, and create the row when it is missing."""
    row = await session.get(MeetingSettings, 1)
    if row is None:
        row = MeetingSettings(id=1)
        session.add(row)
    for attr, value in values.items():
        setattr(row, attr, value)
    await session.commit()
