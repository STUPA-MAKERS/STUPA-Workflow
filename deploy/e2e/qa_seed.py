"""QA seed: one principal per role, each with a ready-made session cookie.

This exists for the manual/Playwright QA sweep against the local stack. It writes ONLY
identity rows — principals with their OIDC groups and the OIDC mappings from a group to
a team role — plus one signed session cookie per role. Every piece of domain config (the
application type, the form, the flow, budgets, meetings) is created afterwards through
the REST API, so the QA data goes through the same validation as real data.

Minting a cookie with `create_principal_session` is the same trick `deploy/e2e/seed.py`
uses: it is the app's own signing function, not a backdoor, and it only runs here.

The IdP is the only source of the roles with the source `oidc` (spec 003704). The seed
thus writes no membership by hand. It sets the group cache `principal.oidc_groups`,
which an OIDC login would fill, and calls the backend sync `sync_all_memberships`,
which writes the memberships from the OIDC mappings. A later login or a later change of
a mapping gives the same rows.

The group `role-<role>` gives a role of the root team. The group `team-<team>` gives the
role `member` of that team. The group `team-<team>-<role>` gives a further role of
that team.

The team memberships matter for voting: `team.vote.cast` comes from an active membership
whose team role carries it, never from a role of the root team.

If you log in through a real IdP (for example the local Keycloak of
`docker-compose.keycloak.yml`), put each user into the groups of `PEOPLE`. The sync
replaces the memberships at each login with the groups that the IdP sends.

Output: ``${E2E_ARTIFACTS}/qa.json`` with the cookie name and one cookie per role.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import get_sessionmaker
from app.modules.auth.membership_sync import sync_all_memberships
from app.modules.auth.models import Principal
from app.modules.auth.sessions import create_principal_session
from app.modules.teams.models import OidcMapping, Role, RolePermission, Team
from app.settings import get_settings

ARTIFACTS = pathlib.Path(os.environ.get("E2E_ARTIFACTS", "/artifacts"))

# The teams that migration 0002 seeds (the team migration keeps the ids), by a short key
# of this seed.
TEAMS: dict[str, uuid.UUID] = {
    "stupa": uuid.UUID("00000000-0000-0000-0000-0000000060e1"),
    "asta": uuid.UUID("00000000-0000-0000-0000-0000000060e3"),
}

# (sub, email, display name, root role key or None, team key or None, team role)
PEOPLE: list[tuple[str, str, str, str | None, str | None, str | None]] = [
    ("qa-admin", "admin@qa.test", "Alina Admin", "admin", "stupa", "vorstand"),
    ("qa-manager", "manager@qa.test", "Mara Manager", "manager", "stupa", "manager"),
    ("qa-finance", "finance@qa.test", "Fabio Finanzen", "finance", "asta", "member"),
    ("qa-protocol", "protocol@qa.test", "Pia Protokoll", "protocol", "stupa", "member"),
    ("qa-member", "member@qa.test", "Mika Mitglied", "member", "stupa", "member"),
    # No role and no membership: the "signed in but entitled to nothing" case, which is
    # what every RBAC gate has to hold against.
    ("qa-nobody", "nobody@qa.test", "Nils Ohnerolle", None, None, None),
]

# The team role that the group `team-<team>` gives.
DEFAULT_TEAM_ROLE = "member"

# Custom team roles that the seed creates in each team that uses them. `protokoll` is the
# minute-taker: it can be assigned as keeper and write the minutes.
SEED_TEAM_ROLES: dict[str, tuple[dict[str, str], list[str]]] = {
    "protokoll": (
        {"de": "Protokoll", "en": "Minute-taker"},
        ["team.view", "team.meeting.view", "team.vote.cast", "team.protocol.edit"],
    ),
}

# Team roles IN ADDITION to the role in `PEOPLE` (sub -> [(team, role)]).
# qa-protocol stays a `member` of the StuPa and also gets the group of `protokoll`.
EXTRA_TEAM_ROLES: dict[str, list[tuple[str, str]]] = {
    "qa-protocol": [("stupa", "protokoll")],
}


def _role_group(role_key: str) -> str:
    """Return the OIDC group that gives a role of the root team."""
    return f"role-{role_key}"


def _member_group(team_key: str) -> str:
    """Return the OIDC group that gives the role `member` of a team."""
    return f"team-{team_key}"


def _team_role_group(team_key: str, role_key: str) -> str:
    """Return the OIDC group that gives a further role of a team."""
    return f"team-{team_key}-{role_key}"


def _groups_of(
    role_key: str | None,
    team_key: str | None,
    team_role_key: str | None,
    extra: list[tuple[str, str]] | None = None,
) -> list[str]:
    """Return the OIDC groups of one person in `PEOPLE`, plus its extra team roles."""
    groups: list[str] = []
    if role_key is not None:
        groups.append(_role_group(role_key))
    if team_key is not None:
        groups.append(_member_group(team_key))
        role = team_role_key or DEFAULT_TEAM_ROLE
        if role != DEFAULT_TEAM_ROLE:
            groups.append(_team_role_group(team_key, role))
    for extra_team, extra_role in extra or []:
        group = _team_role_group(extra_team, extra_role)
        if group not in groups:
            groups.append(group)
    return groups


# Each root group maps to one role of the root team.
ROOT_ROLES = ("admin", "manager", "finance", "protocol", "member")

# (group, team key, role key) for every team group that `PEOPLE` uses.
TEAM_MAPPINGS = sorted(
    {(_member_group(t), t, DEFAULT_TEAM_ROLE) for _, _, _, _, t, _ in PEOPLE if t is not None}
    | {
        (_team_role_group(t, r), t, r)
        for _, _, _, _, t, r in PEOPLE
        if t is not None and r is not None and r != DEFAULT_TEAM_ROLE
    }
    | {(_team_role_group(t, r), t, r) for pairs in EXTRA_TEAM_ROLES.values() for t, r in pairs}
)


async def _root_id(session) -> uuid.UUID:
    root = (
        await session.execute(select(Team.id).where(Team.is_root.is_(True)))
    ).scalar_one_or_none()
    if root is None:
        raise SystemExit("qa_seed: kein Wurzel-Team vorhanden — lief die Migration?")
    return root


async def _role(session, team_id: uuid.UUID, key: str) -> uuid.UUID | None:
    return (
        await session.execute(select(Role.id).where(Role.team_id == team_id, Role.key == key))
    ).scalar_one_or_none()


async def _ensure_role(session, team_id: uuid.UUID, key: str) -> uuid.UUID | None:
    """Return the role `key` of the team; create it when `SEED_TEAM_ROLES` names it."""
    found = await _role(session, team_id, key)
    spec = SEED_TEAM_ROLES.get(key)
    if found is not None or spec is None:
        return found
    name_i18n, permissions = spec
    role = Role(team_id=team_id, key=key, name_i18n=name_i18n, source="oidc")
    session.add(role)
    await session.flush()
    for perm in permissions:
        await session.execute(
            pg_insert(RolePermission)
            .values(role_id=role.id, permission=perm)
            .on_conflict_do_nothing()
        )
    return role.id


async def _ensure_mapping(session, group: str, role_id: uuid.UUID) -> None:
    existing = (
        await session.execute(
            select(OidcMapping.id).where(
                OidcMapping.oidc_group == group, OidcMapping.role_id == role_id
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        session.add(OidcMapping(oidc_group=group, role_id=role_id))


async def _ensure_mappings(session, root: uuid.UUID) -> dict[str, uuid.UUID]:
    """Write the OIDC mappings; return the roles of the root team by key."""
    roles: dict[str, uuid.UUID] = {}
    for key in ROOT_ROLES:
        rid = await _role(session, root, key)
        if rid is not None:
            roles[key] = rid
            await _ensure_mapping(session, _role_group(key), rid)
    for group, team_key, role_key in TEAM_MAPPINGS:
        rid = await _ensure_role(session, TEAMS[team_key], role_key)
        if rid is not None:
            await _ensure_mapping(session, group, rid)
    await session.flush()
    return roles


async def _ensure_principal(session, sub: str, email: str, name: str) -> Principal:
    row = (
        await session.execute(select(Principal).where(Principal.sub == sub))
    ).scalar_one_or_none()
    if row is None:
        row = Principal(sub=sub, email=email, display_name=name)
        session.add(row)
        await session.flush()
    return row


async def main() -> None:
    """Write the principals, the mappings and the memberships, then the cookies."""
    settings = get_settings()
    maker = get_sessionmaker()
    cookies: dict[str, str] = {}
    subs: dict[str, str] = {}

    async with maker() as session:
        root = await _root_id(session)
        roles = await _ensure_mappings(session, root)

        for sub, email, name, role_key, team_key, team_role_key in PEOPLE:
            principal = await _ensure_principal(session, sub, email, name)
            # The group cache that an OIDC login would fill.
            principal.oidc_groups = _groups_of(
                role_key, team_key, team_role_key, EXTRA_TEAM_ROLES.get(sub)
            )

            label = sub.removeprefix("qa-")
            cookies[label] = await create_principal_session(
                session,
                secret=settings.session_secret,
                principal_id=principal.id,
                expires_at=datetime.now(UTC) + timedelta(days=30),
                refresh_token=None,
                id_token=None,
            )
            subs[label] = sub

        # The same sync that runs after each change of a mapping. It writes the
        # memberships of every principal from its OIDC groups.
        await session.flush()
        await sync_all_memberships(session)
        await session.commit()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    payload = {
        "sessionCookieName": settings.session_cookie_name,
        "cookies": cookies,
        "subs": subs,
        "teams": {k: str(v) for k, v in TEAMS.items()},
        "roles": {k: str(v) for k, v in roles.items()},
    }
    (ARTIFACTS / "qa.json").write_text(json.dumps(payload, indent=2))
    print("qa_seed: ok ->", ARTIFACTS / "qa.json")
    for label in cookies:
        print("  role:", label)


if __name__ == "__main__":
    asyncio.run(main())
