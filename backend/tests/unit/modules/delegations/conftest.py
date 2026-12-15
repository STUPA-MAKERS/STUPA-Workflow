"""Shared fixtures of the delegation unit tests.

The service reads the substitute pool through `delegations.pool`. The real
helpers read the substitute memberships of the team model. The fake session of these tests
answers each `execute` from a queue, so the fixture puts helpers in place that
read one queued result each, as the former inline pool queries did. The pool
seat lookup (`pool_seat_for`) finds no seat, and the teams of the caller
(`gremium_member_ids`) come from one queued result; `test_pool_seat.py` covers it.
`tests/unit/modules/delegations/test_pool.py` covers the real helpers.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import literal, select

from app.modules.delegations import service as service_mod


async def _one_queued_set(session: Any, *_args: Any, **_kw: Any) -> set[UUID]:
    return set((await session.execute(select(literal(1)))).scalars().all())


async def _queued_member_ids(session: Any, *_args: Any, **_kw: Any) -> set[UUID]:
    """Read the teams of the caller from one queued result: team ids or ``(team_id, role)``."""
    rows = (await session.execute(select(literal(1)))).all()
    return {row[0] if isinstance(row, tuple) else row for row in rows}


async def _no_seat(*_args: Any, **_kw: Any) -> None:
    return None


@pytest.fixture(autouse=True)
def _queued_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service_mod, "substitutes_for", _one_queued_set)
    monkeypatch.setattr(service_mod, "substitute_gremien_for_sub", _one_queued_set)
    monkeypatch.setattr(service_mod, "pool_seat_for", _no_seat)
    monkeypatch.setattr(service_mod, "gremium_member_ids", _queued_member_ids)
