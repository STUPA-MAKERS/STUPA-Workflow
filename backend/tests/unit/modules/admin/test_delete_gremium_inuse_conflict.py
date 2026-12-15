"""``delete_gremium`` must return 409 (ConflictError), not 500.

The conflict applies when an application type of the Gremium still holds applications.
``application_type.gremium_id`` cascades, but ``application.type_id`` is RESTRICT.
Without the check up front the delete breaks the foreign key. The caller then gets a 500
(IntegrityError) instead of a clean 409, and the service writes an audit row for a delete
that cannot succeed.

The test needs no DB. An ``AsyncSession`` fake replaces Docker and Postgres.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from app.modules.admin.service import ConfigService
from app.modules.auth.principal import Principal
from app.shared.errors import ConflictError
from tests._support.principals import ROOT_TEAM_PERMISSIONS


class _FakeSession:
    """Minimal ``AsyncSession`` stub for ``delete_gremium``.

    The first ``scalar`` returns the locked Gremium, the next ones the ``in_use`` hit
    and the ``deciding`` hit, or ``None``. ``execute``, ``commit`` and ``delete`` count their calls.
    The test proves that a conflict writes *no* audit row and runs *no* commit.
    """

    def __init__(
        self,
        *,
        gremium: Any,
        in_use: Any = None,
        deciding: Any = None,
        budget: Any = None,
        history: Any = None,
    ) -> None:
        self._scalars = [gremium, history, in_use, deciding, budget]
        self.statements: list[Any] = []
        self.deleted: list[Any] = []
        self.execute_calls = 0
        self.committed = 0

    async def scalar(self, stmt: Any) -> Any:
        self.statements.append(stmt)
        return self._scalars.pop(0)

    async def execute(self, _stmt: Any) -> Any:  # pragma: no cover - guarded path
        self.execute_calls += 1
        raise AssertionError("audit/execute must not run on a doomed delete")

    async def delete(self, obj: Any) -> None:  # pragma: no cover - guarded path
        self.deleted.append(obj)

    async def commit(self) -> None:  # pragma: no cover - guarded path
        self.committed += 1


_ADMIN = Principal(sub="admin", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))


class _Row:
    def __init__(self, **kw: Any) -> None:
        for k, v in kw.items():
            setattr(self, k, v)


@pytest.mark.asyncio
async def test_delete_gremium_with_in_use_type_raises_conflict() -> None:
    """Raise Conflict for a gremium whose application type is in use.

    The Gremium row is locked first, so a concurrent meeting insert waits. An application
    counts through its type and through its own gremium, because a type can move to
    another gremium while its applications keep this one. A refused delete writes no
    audit row, deletes nothing and commits nothing.
    """
    gid = uuid.uuid4()
    gremium = _Row(id=gid)
    session = _FakeSession(gremium=gremium, in_use=uuid.uuid4())
    svc = ConfigService(session)  # type: ignore[arg-type]

    with pytest.raises(ConflictError):
        await svc.delete_gremium(gid, _ADMIN)

    lock = str(session.statements[0])
    assert "FROM team JOIN team_meeting_settings" in lock and "FOR UPDATE" in lock
    in_use = str(session.statements[2])
    assert "application_type.gremium_id = " in in_use
    assert " OR application.gremium_id = " in in_use
    assert session.execute_calls == 0
    assert session.deleted == []
    assert session.committed == 0


@pytest.mark.asyncio
async def test_delete_gremium_that_decides_a_vote_raises_conflict() -> None:
    """Flow variant B: a Gremium that decides a running vote cannot go away."""
    gid = uuid.uuid4()
    session = _FakeSession(gremium=_Row(id=gid), in_use=None, deciding=uuid.uuid4())
    svc = ConfigService(session)  # type: ignore[arg-type]

    with pytest.raises(ConflictError) as err:
        await svc.delete_gremium(gid, _ADMIN)
    assert err.value.code == "gremium_decides_vote"
    assert session.deleted == []
    assert session.committed == 0


@pytest.mark.asyncio
async def test_delete_gremium_with_a_budget_raises_conflict() -> None:
    """(spec 000844): a Gremium that a budget belongs to cannot go away."""
    gid = uuid.uuid4()
    session = _FakeSession(gremium=_Row(id=gid), in_use=None, budget=uuid.uuid4())
    svc = ConfigService(session)  # type: ignore[arg-type]

    with pytest.raises(ConflictError) as err:
        await svc.delete_gremium(gid, _ADMIN)
    assert err.value.code == "gremium_has_budget"
    assert "budget.gremium_id = " in str(session.statements[4])
    assert (session.deleted, session.committed, session.execute_calls) == ([], 0, 0)


@pytest.mark.asyncio
async def test_delete_gremium_with_membership_history_raises_conflict() -> None:
    """(spec 003566): a team with a membership, also an ended one, cannot go away."""
    gid = uuid.uuid4()
    session = _FakeSession(gremium=_Row(id=gid), history=uuid.uuid4())
    svc = ConfigService(session)  # type: ignore[arg-type]

    with pytest.raises(ConflictError) as err:
        await svc.delete_gremium(gid, _ADMIN)
    assert err.value.code == "team_has_history"
    assert (session.deleted, session.committed, session.execute_calls) == ([], 0, 0)
