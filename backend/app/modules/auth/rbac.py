"""RBAC resolution through the holder query of the module ``teams`` (spec 003522).

The roles of the root team give the roles and the permissions of a principal; the
roles of each other team give its permissions in that team. The OIDC groups no longer
give a right by themselves: the sync turns them into memberships with the source
``oidc``. A role with ``vote.cast`` in a team gives the namespaced ``vote:`` key.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.teams import holders

#: The internal namespace of the voting eligibility. It belongs to this resolver alone.
#: `resolve_principal` drops every incoming OIDC group claim that uses it, so a key in
#: this namespace always proves an active `vote.cast` membership.
VOTE_GROUP_PREFIX = "vote:"


def vote_group_key(gremium_id: object) -> str:
    """Build the namespaced group key for the voting eligibility in a Gremium.

    The cast gate depends on a real `vote.cast` membership in the Gremium. It must never
    depend on a raw OIDC group claim. The prefix of the internal key, `vote:<uuid>`,
    keeps the two apart: a claim that equals a Gremium UUID string misses the prefix,
    and a claim that carries the prefix never enters the group set. `Vote.eligible_group`
    stays the bare UUID as text. The voting service derives this prefixed key from it for
    the membership check.
    """
    return f"{VOTE_GROUP_PREFIX}{gremium_id}"


async def resolve_principal(db: AsyncSession, row: PrincipalRow, now: datetime) -> Principal:
    """Resolve a `principal` row into a full `Principal` with roles, permissions, groups.

    The ``vote:`` namespace is reserved for the membership step. An IdP can emit any
    group name, including one that copies the internal key, and the cast gate reads
    that key as proof of an active ``vote.cast`` membership. The resolver therefore
    drops such a claim at the door, and a ``group_mapping`` on a reserved name stays
    without effect.

    An active Gremium role with ``vote.cast`` is the only source of the voting
    eligibility: ``vote.cast`` is no global permission, and a vote names a gremium
    UUID as its eligible group. The cast gate checks the namespaced key
    ``vote:<gremium_id>`` from ``vote_group_key``, never the bare UUID, so a matching
    OIDC group claim cannot satisfy it. A user who only follows a meeting goes
    through ``MeetingService.is_member``, a separate query.
    """
    claimed = {
        g
        for g in (str(raw) for raw in (row.oidc_groups or []))
        if not g.startswith(VOTE_GROUP_PREFIX)
    }
    del now
    root = await holders.root_team_id(db)
    roles = await holders.held_roles(db, row.id)
    by_team = await holders.permissions_by_team(db, row.id)
    root_perms = set(by_team.get(root, frozenset())) if root is not None else set[str]()
    root_keys = [r.key for r in roles if r.team_id == root]
    if holders.MEMBER_ROLE_KEY in root_keys and not await holders.role_gives(
        db, root, holders.MEMBER_ROLE_KEY, holders.TEAM_VIEW
    ):
        root_perms.discard(holders.TEAM_VIEW)
    team_perms = {tid: perms for tid, perms in by_team.items() if tid != root}
    if root is not None and holders.MEMBER_ROLE_KEY in root_keys:
        team_perms[root] = frozenset({holders.TEAM_VIEW})
    vote_keys = {vote_group_key(tid) for tid, perms in team_perms.items() if "vote.cast" in perms}
    return Principal(
        sub=row.sub,
        email=row.email,
        display_name=row.display_name,
        roles=sorted(root_keys),
        permissions=root_perms,
        groups=claimed | vote_keys,
        account_id=row.id,
        team_permissions=team_perms,
    )
