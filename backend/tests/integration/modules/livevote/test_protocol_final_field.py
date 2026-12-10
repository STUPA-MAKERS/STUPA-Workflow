"""The field ``protocolFinal`` of a meeting (spec 003417).

The row menu of the list opens the settings dialog, which locks a closed meeting with a
final protocol (spec 000982). So the list and the read of one meeting carry the field.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.deps import get_current_principal
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from tests.integration.modules.livevote.conftest import seed

pytestmark = pytest.mark.integration


async def _reader(maker: async_sessionmaker[AsyncSession], api: FastAPI) -> None:
    sub = f"reader-{uuid.uuid4().hex[:8]}"
    async with maker() as session:
        session.add(PrincipalRow(sub=sub, display_name="R", email=f"{sub}@x.de"))
        await session.commit()
    api.dependency_overrides[get_current_principal] = lambda: Principal(
        sub=sub, permissions={"meeting.edit_all"}
    )


@pytest.mark.parametrize(
    ("protocol", "expected"), [("final", True), ("draft", False), (None, False)]
)
async def test_protocol_final_in_list_and_read(
    maker: async_sessionmaker[AsyncSession],
    api: FastAPI,
    protocol: str | None,
    expected: bool,
) -> None:
    """(spec 003417): ``protocolFinal`` follows the status of the protocol."""
    s = await seed(maker, status="closed", protocol=protocol)
    await _reader(maker, api)
    with TestClient(api) as client:
        read = client.get(f"/api/meetings/{s.meeting_id}")
        listed = client.get("/api/meetings", params={"gremiumId": str(s.gremium_id)})
    assert read.status_code == 200, read.text
    assert listed.status_code == 200, listed.text
    row = next(m for m in listed.json() if m["id"] == str(s.meeting_id))
    assert (read.json()["protocolFinal"], row["protocolFinal"]) == (expected, expected)
