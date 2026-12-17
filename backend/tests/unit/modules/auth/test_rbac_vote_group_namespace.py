"""A held team role with `team.vote.cast` adds a namespaced group key.

The membership adds `vote:<team_id>` to `Principal.groups`, not the bare UUID as
text. A coincident OIDC group claim can therefore not satisfy the Team cast
eligibility.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.modules.auth import rbac
from app.modules.auth.models import Principal as PrincipalRow
from tests._support.auth_fakes import fake_session
from tests._support.principals import patch_holdings

NOW = datetime(2026, 6, 5, 12, 0, tzinfo=UTC)


async def test_vote_cast_membership_emits_namespaced_group_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Emit a namespaced group key for a team role with ``team.vote.cast``.

    The bare UUID string must not serve as the cast key.
    """
    row = PrincipalRow(sub="u", email=None, display_name=None, oidc_groups=None)
    row.id = uuid4()
    gid = UUID("11111111-1111-1111-1111-111111111111")
    patch_holdings(monkeypatch, root=uuid4(), by_team={gid: frozenset({"team.vote.cast"})})
    p = await rbac.resolve_principal(fake_session(), row, NOW)
    assert rbac.vote_group_key(gid) in p.groups
    assert str(gid) not in p.groups
