"""Unit tests for the pool helpers in `gremien.pool` over `teams.substitutes`.

The pool of a team is the set of the holders of its roles with
``delegation.substitute`` (spec 003524). The fake session answers each statement
from a queue. These tests cover the Python side: the statements and the result sets.
The integration suite runs the same helpers against Postgres.
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy.dialects import postgresql

from app.modules.gremien import pool
from tests._support.flow_fakes import fake_session, result

GREMIUM_ID = uuid4()


def _sql(stmt: object) -> str:
    return str(stmt.compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]


def _membership(principal_id: object) -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), principal_id=principal_id)


async def test_substitutes_for_reads_the_substitute_memberships() -> None:
    a, b = uuid4(), uuid4()
    db = fake_session(result(_membership(a), _membership(b), _membership(a)))
    assert await pool.substitutes_for(db, GREMIUM_ID, uuid4()) == {a, b}
    sql = _sql(db.statements[0])
    assert "team_membership" in sql
    assert "team_role_permission.permission = " in sql
    assert "team_membership_represents" in sql
    assert "delegation_substitute" not in sql


async def test_substitute_gremien_by_sub_reads_the_account_first() -> None:
    g = uuid4()
    db = fake_session(result(g))
    db.scalar_results.append(uuid4())
    assert await pool.substitute_gremien_for_sub(db, "sub-1") == {g}
    assert "team_membership" in _sql(db.statements[-1])


async def test_substitute_gremien_by_unknown_sub_is_empty() -> None:
    db = fake_session()
    assert await pool.substitute_gremien_for_sub(db, "nobody") == set()


async def test_members_for_substitute_splits_listed_and_everyone() -> None:
    """A membership with an empty list represents every voting member (spec 003563)."""
    a = uuid4()
    listed, everyone = _membership(uuid4()), _membership(uuid4())
    db = fake_session(result(listed, everyone), result((listed.id, a)))
    assert await pool.members_for_substitute(db, GREMIUM_ID, uuid4()) == ({a}, True)
    db = fake_session(result(listed), result((listed.id, a)))
    assert await pool.members_for_substitute(db, GREMIUM_ID, uuid4()) == ({a}, False)
    assert await pool.members_for_substitute(fake_session(result()), GREMIUM_ID, uuid4()) == (
        set(),
        False,
    )
