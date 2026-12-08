"""The global right ``meeting.edit_all`` (spec 003318).

The holder has no role in the Gremium. It reads every meeting, creates one, changes its
settings and its agenda items, and gets 403 for the start of the meeting and the done
mark, which stay with the rights of the Gremium.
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


async def _editor(maker: async_sessionmaker[AsyncSession], api: FastAPI, perms: set[str]) -> None:
    """Sign in a new person without a Gremium role who holds ``perms``."""
    sub = f"edit-all-{uuid.uuid4().hex[:8]}"
    async with maker() as session:
        session.add(PrincipalRow(sub=sub, display_name="E", email=f"{sub}@x.de"))
        await session.commit()
    api.dependency_overrides[get_current_principal] = lambda: Principal(sub=sub, permissions=perms)


async def test_edit_all_edits_every_meeting(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003318): read, create, settings and agenda items without a Gremium role."""
    s = await seed(maker, status="planned", items=2)
    await _editor(maker, api, {"meeting.edit_all"})
    meeting = f"/api/meetings/{s.meeting_id}"
    agenda = f"{meeting}/agenda"
    with TestClient(api) as client:
        read = client.get(meeting)
        assert read.status_code == 200, read.text
        assert (read.json()["canEdit"], read.json()["canManage"]) == (True, False)
        created = client.post(
            "/api/meetings",
            json={
                "gremiumId": str(s.gremium_id),
                "title": "Neu",
                "date": "2026-11-01",
                "startTime": "18:00",
            },
        )
        assert created.status_code in (200, 201), created.text
        settings = client.patch(
            meeting, json={"title": "Vollversammlung", "location": "Raum 9-042", "form": "hybrid"}
        )
        assert settings.status_code == 200, settings.text
        added = client.post(agenda, json={"title": "Neu"})
        assert added.status_code == 200, added.text
        text = client.patch(f"{agenda}/{s.item_ids[0]}", json={"title": "Umbenannt", "body": "x"})
        assert text.status_code == 200, text.text
        order = client.put(
            f"{agenda}/order", json={"itemIds": [str(i["id"]) for i in added.json()[::-1]]}
        )
        assert order.status_code == 200, order.text
        removed = client.delete(f"{agenda}/{s.item_ids[1]}")
        assert removed.status_code == 200, removed.text
        start = client.patch(meeting, json={"status": "live"})
        done = client.put(f"{agenda}/{s.item_ids[0]}/done", json={"done": True})
    assert [start.status_code, done.status_code] == [403, 403]


async def test_without_edit_all_no_foreign_meeting(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003318): a person without the right and without a role reads nothing."""
    s = await seed(maker, status="planned")
    await _editor(maker, api, set())
    with TestClient(api) as client:
        res = client.get(f"/api/meetings/{s.meeting_id}")
    assert res.status_code == 403, res.text
