"""Every group of persons becomes a team with roles, memberships and OIDC mappings.

The upgrade builds the organisation model (spec 003513) and takes the rows of the old
model into it (specs 003525, 003560, 003561, 003562, 003588):

- It adds the tables ``team_role``, ``team_role_permission``, ``team_membership``,
  ``team_membership_represents``, ``oidc_mapping`` and ``team_id_alias`` and the new
  columns of ``team``.
- It makes the root team with the name of the site and the slug ``organisation``.
- Each Gremium becomes a team with the id of the Gremium. The own team of the Gremium
  goes into it: each foreign key to the old id points to the Gremium id, and
  ``team_id_alias`` maps the old id.
- Each global role becomes a role of the root team, each Gremium role a role of the
  team of its Gremium, both with the same id. Each free team gets the roles ``leitung``
  and ``mitglied``, each Gremium with a substitute pool the role ``vertretung``.
- Each old member row becomes a membership, each old group mapping an OIDC mapping.
- Each free board becomes a team with only the feature ``board``.
- The permissions are renamed, joined and split (spec 003562).

The old tables stay and nothing writes them any more (spec 003564). The downgrade drops
the new tables and columns, gives each own team of a Gremium its old id back and turns
the board teams back into free boards.

Revision ID: 7b2b903d54bd
Revises: e376d9a66ce2
Create Date: 2026-12-15 12:00:00.000000
"""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op

logger = logging.getLogger("alembic.runtime.migration")

revision: str = "7b2b903d54bd"
down_revision: str | None = "e376d9a66ce2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: Old key -> new keys of the same role (spec 003562).
RENAMES: dict[str, tuple[str, ...]] = {
    "admin.gremien": ("admin.teams",),
    "admin.group_mappings": ("admin.roles",),
    "gremien.gremium_roles": ("admin.roles",),
    "admin.delegations": ("admin.offices",),
    "admin.order_statuses": ("admin.statuses",),
    "admin.event_statuses": ("admin.statuses",),
    "admin.paperless": ("admin.integrations",),
    "admin.pretix": ("admin.integrations",),
    "admin.mollie": ("admin.integrations",),
    "admin.calendars": ("admin.integrations",),
    "admin.link_hosts": ("admin.integrations",),
    "privacy.manage": ("privacy.erase", "privacy.export", "admin.privacy"),
    "todo.create_board": ("team.create",),
    "gremium.view_all": ("team.view",),
    "team.view_all": ("team.view",),
    "meeting.view_all": ("meeting.view",),
    "meeting.edit_all": ("meeting.view", "agenda.write"),
    "todo.read_all": ("todo.read",),
    "todo.all": ("todo.read", "todo.write"),
}

TEAM_KEYS = [
    "team.view",
    "team.manage",
    "team.roles",
    "info.write",
    "members.notify",
    "meeting.view",
    "agenda.write",
    "session.manage",
    "meeting.delete_finalized",
    "vote.manage",
    "vote.cast",
    "protocol.write",
    "protocol.finalize",
    "todo.read",
    "todo.write",
    "todo.configure",
    "delegation.substitute",
]
ORG_KEYS = [
    "application.read",
    "application.read_all",
    "application.transition",
    "application.force_status",
    "application.record_decision",
    "application.amend_decision",
    "application.manage",
    "application.edit_any",
    "application.delete",
    "application.archive",
    "application.create_on_behalf",
    "application.change_type",
    "application.export",
    "budget.view",
    "budget.structure",
    "budget.book",
    "budget.plan.set_state",
    "finance.export",
    "order.manage",
    "invoice.manage",
    "calendar.manage",
    "calendar.publish",
    "document.view",
    "document.manage",
    "graph.view",
    "team.create",
    "paperless.use",
    "pretix.use",
    "mcp.use",
    "admin.site",
    "admin.features",
    "admin.translations",
    "admin.teams",
    "admin.roles",
    "admin.offices",
    "admin.users",
    "admin.users.merge",
    "admin.users.revoke_groups",
    "admin.types",
    "admin.types_delete",
    "form.configure",
    "flow.configure",
    "admin.statuses",
    "admin.deadlines",
    "admin.cd_variants",
    "admin.documents",
    "admin.integrations",
    "admin.notifications",
    "webhook.manage",
    "audit.read",
    "audit.verify",
    "audit.revert",
    "privacy.erase",
    "privacy.export",
    "admin.privacy",
    "backup.manage",
]
CATALOGUE = set(TEAM_KEYS) | set(ORG_KEYS)

LEITUNG = ("Leitung", "Lead")
MITGLIED = ("Mitglied", "Member")
VERTRETUNG = ("Vertretung", "Substitute")


def _new_keys(keys: set[str]) -> set[str]:
    """Rename the keys of one role and drop each key outside the catalogue."""
    out: set[str] = set()
    for key in keys:
        out.update(RENAMES.get(key, (key,)))
    return out & CATALOGUE


def _slug(text: str) -> str:
    table = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower().translate(table)).strip("-")
    return slug or "team"


class _Slugs:
    """Hand out unique slugs; a collision gets a number suffix."""

    def __init__(self, taken: set[str]) -> None:
        self.taken = set(taken)

    def take(self, text: str) -> str:
        base = _slug(text)
        slug, n = base, 2
        while slug in self.taken:
            slug, n = f"{base}-{n}", n + 1
        self.taken.add(slug)
        return slug


def _create_tables() -> None:
    """Create the new tables and columns; a fresh database has them from 0001."""
    conn = op.get_bind()
    if conn.execute(sa.text("SELECT to_regclass('team_role')")).scalar() is not None:
        op.execute("ALTER TABLE team DROP CONSTRAINT IF EXISTS ck_team_name")
        op.execute("ALTER TABLE team DROP CONSTRAINT IF EXISTS ck_team_inherent_root")
        return
    op.execute(
        """
        ALTER TABLE team
            DROP CONSTRAINT IF EXISTS ck_team_name,
            DROP CONSTRAINT IF EXISTS ck_team_inherent_root,
            ADD COLUMN slug TEXT,
            ADD COLUMN is_root BOOLEAN DEFAULT false NOT NULL,
            ADD COLUMN features TEXT[] DEFAULT '{board,info}' NOT NULL,
            ADD COLUMN chair_role_id UUID,
            ADD COLUMN default_lang TEXT DEFAULT 'de' NOT NULL,
            ADD COLUMN cd_variant_id UUID,
            ADD COLUMN archived_at TIMESTAMP WITH TIME ZONE,
            ADD CONSTRAINT uq_team_slug UNIQUE (slug),
            ADD CONSTRAINT fk_team_cd_variant_id_cd_variant FOREIGN KEY (cd_variant_id)
                REFERENCES cd_variant (id) ON DELETE SET NULL,
            ADD CONSTRAINT ck_team_root_parent CHECK (NOT is_root OR parent_id IS NULL),
            ADD CONSTRAINT ck_team_features CHECK (features <@ ARRAY[
                'meetings', 'substitutes', 'board', 'info', 'calendar'
            ]::text[]),
            ADD CONSTRAINT ck_team_substitutes_need_meetings
                CHECK (NOT ('substitutes' = ANY(features)) OR 'meetings' = ANY(features))
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_team_root ON team (is_root) WHERE is_root")
    for ddl in _DDL:
        op.execute(ddl)


_DDL: tuple[str, ...] = (
    "CREATE TABLE team_role ("
    "team_id UUID NOT NULL, key TEXT NOT NULL, name_i18n JSONB DEFAULT '{}' NOT NULL, "
    "source TEXT DEFAULT 'oidc' NOT NULL, holder_limit INTEGER, term_end_day INTEGER, "
    "term_end_month INTEGER, id UUID DEFAULT gen_random_uuid() NOT NULL, "
    "created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, "
    "CONSTRAINT pk_team_role PRIMARY KEY (id), "
    "CONSTRAINT uq_team_role_team_key UNIQUE (team_id, key), "
    "CONSTRAINT ck_team_role_source CHECK (source IN ('oidc', 'manual')), "
    "CONSTRAINT ck_team_role_holder_limit CHECK (holder_limit IS NULL OR holder_limit >= 1), "
    "CONSTRAINT ck_team_role_term_end_pair "
    "CHECK ((term_end_day IS NULL) = (term_end_month IS NULL)), "
    "CONSTRAINT fk_team_role_team_id_team FOREIGN KEY (team_id) REFERENCES team (id) "
    "ON DELETE CASCADE)",
    "CREATE INDEX ix_team_role_team_id ON team_role (team_id)",
    "CREATE TABLE team_role_permission ("
    "role_id UUID NOT NULL, permission TEXT NOT NULL, "
    "CONSTRAINT pk_team_role_permission PRIMARY KEY (role_id, permission), "
    "CONSTRAINT fk_team_role_permission_role_id_team_role FOREIGN KEY (role_id) "
    "REFERENCES team_role (id) ON DELETE CASCADE)",
    "CREATE TABLE team_membership ("
    "principal_id UUID NOT NULL, role_id UUID NOT NULL, valid_from DATE NOT NULL, "
    "valid_until DATE, source TEXT NOT NULL, granted_by TEXT, "
    "sync_stopped BOOLEAN DEFAULT false NOT NULL, "
    "id UUID DEFAULT gen_random_uuid() NOT NULL, "
    "created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, "
    "CONSTRAINT pk_team_membership PRIMARY KEY (id), "
    "CONSTRAINT ck_team_membership_source CHECK (source IN ('oidc', 'manual', 'bootstrap')), "
    "CONSTRAINT ck_team_membership_term CHECK (valid_until IS NULL OR valid_until >= valid_from), "
    "CONSTRAINT fk_team_membership_principal_id_principal FOREIGN KEY (principal_id) "
    "REFERENCES principal (id) ON DELETE CASCADE, "
    "CONSTRAINT fk_team_membership_role_id_team_role FOREIGN KEY (role_id) "
    "REFERENCES team_role (id) ON DELETE RESTRICT)",
    "CREATE INDEX ix_team_membership_principal_id ON team_membership (principal_id)",
    "CREATE INDEX ix_team_membership_role_id ON team_membership (role_id)",
    "CREATE TABLE team_membership_represents ("
    "membership_id UUID NOT NULL, principal_id UUID NOT NULL, "
    "CONSTRAINT pk_team_membership_represents PRIMARY KEY (membership_id, principal_id), "
    "CONSTRAINT fk_team_membership_represents_membership_id_team_membership "
    "FOREIGN KEY (membership_id) REFERENCES team_membership (id) ON DELETE CASCADE, "
    "CONSTRAINT fk_team_membership_represents_principal_id_principal "
    "FOREIGN KEY (principal_id) REFERENCES principal (id) ON DELETE CASCADE)",
    "CREATE TABLE oidc_mapping ("
    "oidc_group TEXT NOT NULL, role_id UUID NOT NULL, "
    "required_groups TEXT[] DEFAULT '{}' NOT NULL, "
    "excluded_groups TEXT[] DEFAULT '{}' NOT NULL, "
    "id UUID DEFAULT gen_random_uuid() NOT NULL, "
    "CONSTRAINT pk_oidc_mapping PRIMARY KEY (id), "
    "CONSTRAINT uq_oidc_mapping_group_role UNIQUE (oidc_group, role_id), "
    "CONSTRAINT fk_oidc_mapping_role_id_team_role FOREIGN KEY (role_id) "
    "REFERENCES team_role (id) ON DELETE CASCADE)",
    "CREATE INDEX ix_oidc_mapping_oidc_group ON oidc_mapping (oidc_group)",
    "CREATE TABLE team_id_alias ("
    "old_id UUID NOT NULL, team_id UUID NOT NULL, "
    "CONSTRAINT pk_team_id_alias PRIMARY KEY (old_id), "
    "CONSTRAINT fk_team_id_alias_team_id_team FOREIGN KEY (team_id) REFERENCES team (id) "
    "ON DELETE CASCADE)",
    "ALTER TABLE team ADD CONSTRAINT fk_team_chair_role_id FOREIGN KEY (chair_role_id) "
    "REFERENCES team_role (id) ON DELETE SET NULL",
)

#: The foreign keys to ``gremium.id`` that point to ``team.id`` after the upgrade, with
#: their delete rule (spec 003513). The frozen tables of spec 003564 keep theirs.
_GREMIUM_FKS: tuple[tuple[str, str, str], ...] = (
    ("meeting", "gremium_id", "CASCADE"),
    ("protocol", "gremium_id", "CASCADE"),
    ("meeting_delegation", "gremium_id", "CASCADE"),
    ("application_type", "gremium_id", "CASCADE"),
    ("budget_plan_step", "gremium_id", "SET NULL"),
    ("application", "gremium_id", "NO ACTION"),
    ("application", "vote_gremium_id", "SET NULL"),
    ("budget", "gremium_id", "CASCADE"),
    ("budget", "view_gremium_id", "SET NULL"),
    ("budget", "decision_gremium_id", "SET NULL"),
)
#: The tables that keep their foreign key to ``gremium.id`` (spec 003564).
_FROZEN: frozenset[str] = frozenset(
    {
        "gremium_role",
        "gremium_membership",
        "gremium_membership_mapping",
        "delegation_substitute",
        "gremium_info",
        "team",
    }
)
#: The columns of the meeting settings, the same in ``gremium`` and ``team_meeting_settings``.
_SETTINGS = (
    "allow_vote_delegation, delegation_lead_minutes, delegation_allow_external, "
    "delegation_max_per_delegate, delegation_in_elections, quorum_percent, "
    "quorum_min_present, repeat_quorum_percent, term_start_month, guests_may_vote, "
    "protocols_public, protocol_recipients"
)


_RENAME: tuple[str, ...] = (
    "DROP TRIGGER IF EXISTS link_drop_ends ON gremium",
    "ALTER TABLE gremium DROP COLUMN name, DROP COLUMN slug, DROP COLUMN default_lang, "
    "DROP COLUMN cd_variant_id, DROP COLUMN chair_role_id, DROP COLUMN created_at, "
    "ALTER COLUMN id DROP DEFAULT",
    "ALTER TABLE gremium RENAME COLUMN id TO team_id",
    "ALTER TABLE gremium RENAME CONSTRAINT pk_gremium TO pk_team_meeting_settings",
    "ALTER TABLE gremium RENAME CONSTRAINT ck_gremium_delegation_max_per_delegate "
    "TO ck_team_meeting_settings_delegation_max_per_delegate",
    "ALTER TABLE gremium RENAME TO team_meeting_settings",
    "ALTER TABLE team_meeting_settings ADD CONSTRAINT fk_team_meeting_settings_team_id_team "
    "FOREIGN KEY (team_id) REFERENCES team (id) ON DELETE CASCADE",
    "CREATE TRIGGER link_drop_ends AFTER DELETE ON team "
    "FOR EACH ROW EXECUTE FUNCTION link_drop_ends('gremium')",
)
_RENAME_BACK: tuple[str, ...] = (
    "DROP TRIGGER IF EXISTS link_drop_ends ON team",
    "ALTER TABLE team_meeting_settings DROP CONSTRAINT fk_team_meeting_settings_team_id_team",
    "ALTER TABLE team_meeting_settings RENAME CONSTRAINT pk_team_meeting_settings TO pk_gremium",
    "ALTER TABLE team_meeting_settings RENAME CONSTRAINT "
    "ck_team_meeting_settings_delegation_max_per_delegate "
    "TO ck_gremium_delegation_max_per_delegate",
    "ALTER TABLE team_meeting_settings RENAME COLUMN team_id TO id",
    "ALTER TABLE team_meeting_settings RENAME TO gremium",
    "ALTER TABLE gremium ALTER COLUMN id SET DEFAULT gen_random_uuid(), "
    "ADD COLUMN name TEXT, ADD COLUMN slug TEXT, ADD COLUMN cd_variant_id UUID, "
    "ADD COLUMN default_lang TEXT DEFAULT 'de' NOT NULL, ADD COLUMN chair_role_id UUID, "
    "ADD COLUMN created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL",
    "UPDATE gremium g SET name = COALESCE(t.name, ''), slug = COALESCE(t.slug, t.id::text), "
    "default_lang = t.default_lang, cd_variant_id = t.cd_variant_id, "
    "chair_role_id = t.chair_role_id, created_at = t.created_at FROM team t WHERE t.id = g.id",
    "ALTER TABLE gremium ALTER COLUMN name SET NOT NULL, ALTER COLUMN slug SET NOT NULL, "
    "ADD CONSTRAINT uq_gremium_slug UNIQUE (slug), "
    "ADD CONSTRAINT fk_gremium_cd_variant_id_cd_variant FOREIGN KEY (cd_variant_id) "
    "REFERENCES cd_variant (id) ON DELETE RESTRICT",
    "CREATE INDEX ix_trgm_gremium_name ON gremium USING gin (name gin_trgm_ops)",
    "CREATE TRIGGER link_drop_ends AFTER DELETE ON gremium "
    "FOR EACH ROW EXECUTE FUNCTION link_drop_ends('gremium')",
)


def _fk_names(conn: sa.Connection, table: str, column: str, target: str) -> list[str]:
    """Return the names of the foreign keys of ``table.column`` to the table ``target``."""
    return list(
        conn.execute(
            sa.text(
                """
                SELECT con.conname FROM pg_constraint con
                JOIN pg_attribute a
                  ON a.attrelid = con.conrelid AND a.attnum = ANY (con.conkey)
                WHERE con.contype = 'f' AND con.conrelid = to_regclass(:t)
                  AND con.confrelid = to_regclass(:target) AND a.attname = :c
                """
            ),
            {"t": table, "c": column, "target": target},
        ).scalars()
    )


def _repoint(conn: sa.Connection, source: str, target: str) -> None:
    """Point each foreign key of ``_GREMIUM_FKS`` from the table ``source`` to ``target``.

    A fresh database can hold both keys of a column, one from 0001 and one from an older
    migration; the key to ``target`` then stays as it is.
    """
    for table, column, rule in _GREMIUM_FKS:
        for name in _fk_names(conn, table, column, source):
            op.execute(f'ALTER TABLE "{table}" DROP CONSTRAINT "{name}"')
        if not _fk_names(conn, table, column, target):
            op.execute(
                f'ALTER TABLE "{table}" ADD CONSTRAINT "fk_{table}_{column}_{target}" '
                f'FOREIGN KEY ("{column}") REFERENCES {target} (id) ON DELETE {rule}'
            )


def _has_column(conn: sa.Connection, table: str, column: str) -> bool:
    return (
        conn.execute(
            sa.text(
                "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
                "AND table_name = :t AND column_name = :c"
            ),
            {"t": table, "c": column},
        ).scalar()
        is not None
    )


def _team_fks(conn: sa.Connection) -> list[tuple[str, str]]:
    """Return (table, column) of each foreign key to ``team.id``."""
    rows = conn.execute(
        sa.text(
            """
            SELECT kcu.table_name, kcu.column_name
            FROM information_schema.referential_constraints rc
            JOIN information_schema.key_column_usage kcu
              ON kcu.constraint_name = rc.constraint_name
             AND kcu.constraint_schema = rc.constraint_schema
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = rc.unique_constraint_name
             AND ccu.constraint_schema = rc.unique_constraint_schema
            WHERE ccu.table_name = 'team' AND ccu.column_name = 'id'
              AND kcu.table_schema = current_schema()
            """
        )
    ).all()
    return sorted({(t, c) for t, c in rows})


def _insert_role(
    conn: sa.Connection,
    team_id: uuid.UUID,
    key: str,
    names: dict[str, str],
    source: str,
    perms: set[str],
    role_id: uuid.UUID | None = None,
) -> uuid.UUID:
    rid = role_id or uuid.uuid4()
    conn.execute(
        sa.text(
            "INSERT INTO team_role (id, team_id, key, name_i18n, source) "
            "VALUES (:id, :team, :key, CAST(:names AS jsonb), :source)"
        ),
        {"id": rid, "team": team_id, "key": key, "names": _json(names), "source": source},
    )
    for perm in sorted(perms & CATALOGUE):
        conn.execute(
            sa.text("INSERT INTO team_role_permission (role_id, permission) VALUES (:r, :p)"),
            {"r": rid, "p": perm},
        )
    return rid


def _json(value: object) -> str:
    import json

    return json.dumps(value)


def _member(
    conn: sa.Connection,
    principal_id: uuid.UUID,
    role_id: uuid.UUID,
    source: str,
    valid_from: date,
    granted_by: str | None = "system",
) -> uuid.UUID:
    mid = uuid.uuid4()
    conn.execute(
        sa.text(
            "INSERT INTO team_membership (id, principal_id, role_id, valid_from, source, "
            "granted_by) VALUES (:id, :p, :r, :f, :s, :g)"
        ),
        {"id": mid, "p": principal_id, "r": role_id, "f": valid_from, "s": source, "g": granted_by},
    )
    return mid


#: The condition that the account of a row is not merged: a merged account gets no
#: membership (spec 003560). ``col`` is the column with the id of the account.
_NOT_MERGED = (
    "NOT EXISTS (SELECT 1 FROM principal mp WHERE mp.id = {col} AND mp.merged_into IS NOT NULL)"
)


def _missing_member_role(
    conn: sa.Connection, team_id: uuid.UUID, member_of: dict[uuid.UUID, uuid.UUID]
) -> uuid.UUID | None:
    """Make the role ``member`` of a Gremium that has a member mapping but no such role.

    A member mapping becomes an OIDC mapping to the role ``member`` of the team (spec
    003560). Without the role the mapping would go without a sign, and the members of
    the group would lose the read of their team. The new role holds the reads that
    each role of the team of a Gremium gets (spec 003562), and the log names the team.
    A mapping of a Gremium that is gone has no team and stays out.
    """
    exists = conn.execute(sa.text("SELECT 1 FROM team WHERE id = :t"), {"t": team_id}).scalar()
    if exists is None:
        logger.warning("member mapping of the unknown Gremium %s is dropped", team_id)
        return None
    role = _insert_role(
        conn,
        team_id,
        "member",
        {"de": MITGLIED[0], "en": MITGLIED[1]},
        "oidc",
        {"team.view", "meeting.view", "todo.read"},
    )
    member_of[team_id] = role
    logger.warning("the Gremium %s had no role member; the migration made it", team_id)
    return role


def _gremium_mappings(conn: sa.Connection, member_of: dict[uuid.UUID, uuid.UUID]) -> None:
    """Make the OIDC mappings of each Gremium with their conditions (spec 003711).

    The old sync gave a role of a Gremium only to a person in a member group, and only the
    one role with the most permissions, then the lower key. A role mapping thus requires
    a member group and excludes the groups of each role before its role. A member mapping
    excludes each role group. A mapping whose group is in its own excluded groups never
    counts, so the migration does not make it.
    """
    member_groups: dict[uuid.UUID, set[str]] = {}
    for gid, group in conn.execute(
        sa.text("SELECT gremium_id, oidc_group FROM gremium_membership_mapping")
    ).all():
        member_groups.setdefault(gid, set()).add(group)
    by_gremium: dict[uuid.UUID, list[tuple[int, str, uuid.UUID, str]]] = {}
    for gid, rid, key, perms, group in conn.execute(
        sa.text(
            "SELECT r.gremium_id, r.id, r.key, r.permissions, m.oidc_group "
            "FROM gremium_role_mapping m JOIN gremium_role r ON r.id = m.gremium_role_id"
        )
    ).all():
        by_gremium.setdefault(gid, []).append((-len(set(perms or [])), key, rid, group))
    rows: list[tuple[str, uuid.UUID, set[str], set[str]]] = []
    for gid, mapped in by_gremium.items():
        if gid not in member_groups:
            logger.warning("the role mappings of the Gremium %s without a member group go", gid)
            continue
        for rank, key, rid, group in mapped:
            before = {g for r, k, i, g in mapped if i != rid and (r, k) < (rank, key)}
            rows.append((group, rid, member_groups[gid], before))
    for gid, groups in member_groups.items():
        role = member_of.get(gid) or _missing_member_role(conn, gid, member_of)
        if role is not None:
            role_groups = {g for _, _, _, g in by_gremium.get(gid, [])}
            rows.extend((group, role, set(), role_groups) for group in groups)
    for group, role, required, excluded in rows:
        if group in excluded:
            continue
        conn.execute(
            sa.text(
                "INSERT INTO oidc_mapping (oidc_group, role_id, required_groups, "
                "excluded_groups) VALUES (:g, :r, :req, :exc) ON CONFLICT DO NOTHING"
            ),
            {"g": group, "r": role, "req": sorted(required), "exc": sorted(excluded)},
        )


def _today(conn: sa.Connection) -> date:
    return conn.execute(sa.text("SELECT CURRENT_DATE")).scalar_one()


def upgrade() -> None:
    """Build the organisation model and take the rows of the old model into it."""
    _create_tables()
    conn = op.get_bind()
    legacy = _has_column(conn, "team", "gremium_id")
    today = _today(conn)
    fks = [fk for fk in _team_fks(conn) if fk != ("team_id_alias", "team_id")]

    branding = conn.execute(
        sa.text("SELECT branding FROM site_config_version WHERE active LIMIT 1")
    ).scalar()
    site_name = " ".join(str((branding or {}).get("appName") or "").split()) or "STUPA Workflow"
    slugs = _Slugs(set(conn.execute(sa.text("SELECT slug FROM gremium")).scalars()))
    slugs.taken.add("organisation")

    root_id = uuid.uuid4()
    conn.execute(
        sa.text(
            "INSERT INTO team (id, name, slug, is_root, features) "
            "VALUES (:id, :name, 'organisation', true, '{calendar}')"
        ),
        {"id": root_id, "name": site_name},
    )

    # Gremien: a team with the id of the Gremium, the own team goes into it.
    gremien = conn.execute(
        sa.text(
            "SELECT g.id, g.name, g.slug, g.default_lang, g.cd_variant_id, "
            "EXISTS (SELECT 1 FROM delegation_substitute d WHERE d.gremium_id = g.id) "
            "FROM gremium g"
        )
    ).all()
    for gid, name, slug, lang, cd, has_pool in gremien:
        features = ["meetings", "board", "info", "calendar"] + (["substitutes"] if has_pool else [])
        own = (
            conn.execute(sa.text("SELECT id FROM team WHERE gremium_id = :g"), {"g": gid}).scalar()
            if legacy
            else None
        )
        if own is not None:
            conn.execute(sa.text("UPDATE team SET gremium_id = NULL WHERE id = :t"), {"t": own})
        conn.execute(
            sa.text(
                "INSERT INTO team (id, name, slug, features, default_lang, cd_variant_id) "
                "VALUES (:id, :name, :slug, :f, :lang, :cd) "
                "ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, slug = EXCLUDED.slug, "
                "features = EXCLUDED.features, default_lang = EXCLUDED.default_lang, "
                "cd_variant_id = EXCLUDED.cd_variant_id"
            ),
            {"id": gid, "name": name, "slug": slug, "f": features, "lang": lang, "cd": cd},
        )
        if own is not None:
            for table, column in fks:
                conn.execute(
                    sa.text(f'UPDATE "{table}" SET "{column}" = :new WHERE "{column}" = :old'),
                    {"new": gid, "old": own},
                )
            conn.execute(
                sa.text("INSERT INTO team_id_alias (old_id, team_id) VALUES (:o, :t)"),
                {"o": own, "t": gid},
            )
            conn.execute(sa.text("DELETE FROM team WHERE id = :t"), {"t": own})
    op.execute(
        """
        INSERT INTO team_info (team_id, body_md, links, version, updated_at, updated_by)
        SELECT gremium_id, body_md, links, version, updated_at, updated_by FROM gremium_info
        ON CONFLICT (team_id) DO NOTHING
        """
    )

    # Free teams: slug and features.
    for tid, name in conn.execute(
        sa.text(
            "SELECT t.id, t.name FROM team t WHERE NOT t.is_root "
            "AND NOT EXISTS (SELECT 1 FROM gremium g WHERE g.id = t.id) ORDER BY t.created_at"
        )
    ).all():
        conn.execute(
            sa.text("UPDATE team SET slug = :s, features = '{board,info,calendar}' WHERE id = :t"),
            {"s": slugs.take(name or "team"), "t": tid},
        )

    # Global roles -> roles of the root team (same ids).
    # The old role member becomes the role member of each account: it keeps its id and its
    # permissions outside the scope team, and gets no membership and no mapping (spec 003709).
    admin_role: uuid.UUID | None = None
    member_role: uuid.UUID | None = None
    old_roles = conn.execute(sa.text("SELECT id, key, name_i18n FROM role")).all()
    for rid, key, names in old_roles:
        perms = set(
            conn.execute(
                sa.text("SELECT permission FROM role_permission WHERE role_id = :r"), {"r": rid}
            ).scalars()
        )
        new = _new_keys(perms)
        if "budget.book" in new:
            new.add("invoice.manage")
        new -= {"vote.cast", "delegation.substitute"}
        if key == "admin":
            new |= set(ORG_KEYS)
            admin_role = rid
        if key == "member":
            member_role = rid
            new -= set(TEAM_KEYS)
        _insert_role(conn, root_id, key, names or {}, "oidc", new, rid)
    if admin_role is None:
        admin_role = _insert_role(
            conn, root_id, "admin", {"de": "Admin", "en": "Admin"}, "oidc", set(ORG_KEYS)
        )
    if member_role is None:
        member_role = _insert_role(
            conn, root_id, "member", {"de": "Mitglied", "en": "Member"}, "oidc", set()
        )

    # Gremium roles -> roles of the Gremium team (same ids).
    gremium_roles = conn.execute(
        sa.text("SELECT id, gremium_id, key, name_i18n, permissions FROM gremium_role")
    ).all()
    member_of: dict[uuid.UUID, uuid.UUID] = {}
    for rid, gid, key, names, perms in gremium_roles:
        new = _new_keys(set(perms or [])) | {"team.view", "meeting.view", "todo.read"}
        if "session.manage" in new:
            new.add("agenda.write")
        if "team.manage" in new:
            new |= {"team.roles", "info.write"}
        _insert_role(conn, gid, key, names or {}, "oidc", new, rid)
        if key == "member":
            member_of[gid] = rid
    op.execute(
        "UPDATE team t SET chair_role_id = g.chair_role_id FROM gremium g "
        "WHERE g.id = t.id AND g.chair_role_id IS NOT NULL"
    )
    # Gremium memberships (from the IdP) -> memberships with the source oidc.
    for pid, role_id in conn.execute(
        sa.text(
            "SELECT DISTINCT m.principal_id, m.gremium_role_id FROM gremium_membership m "
            f"WHERE {_NOT_MERGED.format(col='m.principal_id')}"
        )
    ).all():
        _member(conn, pid, role_id, "oidc", today)

    # Substitute pool -> role vertretung with represented members.
    pools: dict[tuple[uuid.UUID, uuid.UUID], list[tuple[uuid.UUID | None, date]]] = {}
    for gid, member, sub, created in conn.execute(
        sa.text(
            "SELECT gremium_id, member_principal_id, substitute_principal_id, "
            "created_at::date FROM delegation_substitute d "
            f"WHERE {_NOT_MERGED.format(col='d.substitute_principal_id')}"
        )
    ).all():
        pools.setdefault((gid, sub), []).append((member, created))
    sub_roles: dict[uuid.UUID, uuid.UUID] = {}
    for (gid, sub), rows in sorted(pools.items(), key=lambda kv: str(kv[0])):
        if gid not in sub_roles:
            key = "vertretung"
            taken = set(
                conn.execute(
                    sa.text("SELECT key FROM team_role WHERE team_id = :t"), {"t": gid}
                ).scalars()
            )
            n = 2
            while key in taken:
                key, n = f"vertretung-{n}", n + 1
            sub_roles[gid] = _insert_role(
                conn,
                gid,
                key,
                {"de": VERTRETUNG[0], "en": VERTRETUNG[1]},
                "manual",
                {"delegation.substitute", "team.view", "meeting.view", "todo.read"},
            )
        mid = _member(conn, sub, sub_roles[gid], "manual", min(c for _, c in rows))
        members = [m for m, _ in rows]
        if None not in members:
            for m in sorted({m for m in members if m is not None}, key=str):
                conn.execute(
                    sa.text(
                        "INSERT INTO team_membership_represents (membership_id, principal_id) "
                        "VALUES (:m, :p)"
                    ),
                    {"m": mid, "p": m},
                )

    # Free teams -> roles leitung and mitglied with the members of today.
    free = (
        conn.execute(
            sa.text(
                "SELECT t.id FROM team t WHERE NOT t.is_root "
                "AND NOT EXISTS (SELECT 1 FROM gremium g WHERE g.id = t.id)"
            )
        )
        .scalars()
        .all()
    )
    for tid in free:
        lead = _insert_role(
            conn,
            tid,
            "leitung",
            {"de": LEITUNG[0], "en": LEITUNG[1]},
            "manual",
            {
                "team.view",
                "todo.read",
                "todo.write",
                "team.manage",
                "team.roles",
                "todo.configure",
                "info.write",
            },
        )
        member = _insert_role(
            conn,
            tid,
            "mitglied",
            {"de": MITGLIED[0], "en": MITGLIED[1]},
            "manual",
            {"team.view", "todo.read", "todo.write"},
        )
        for pid, role in conn.execute(
            sa.text(
                "SELECT m.principal_id, m.role FROM team_member m WHERE m.team_id = :t "
                f"AND {_NOT_MERGED.format(col='m.principal_id')}"
            ),
            {"t": tid},
        ).all():
            _member(conn, pid, lead if role == "manager" else member, "manual", today)

    # Bootstrap assignments -> memberships with the source bootstrap.
    for pid, rid in conn.execute(
        sa.text(
            "SELECT DISTINCT a.principal_id, a.role_id FROM role_assignment a "
            f"WHERE a.role_id <> :member AND {_NOT_MERGED.format(col='a.principal_id')}"
        ),
        {"member": member_role},
    ).all():
        _member(conn, pid, rid, "bootstrap", today)

    # Group mappings -> OIDC mappings.
    conn.execute(
        sa.text(
            """
            INSERT INTO oidc_mapping (oidc_group, role_id)
            SELECT DISTINCT oidc_group, role_id FROM group_mapping
            WHERE oidc_group NOT LIKE 'vote:%' AND role_id <> :member
            ON CONFLICT DO NOTHING
            """
        ),
        {"member": member_role},
    )
    _gremium_mappings(conn, member_of)

    # Global roles from the groups of today -> memberships with the source oidc.
    conn.execute(
        sa.text(
            """
            INSERT INTO team_membership (principal_id, role_id, valid_from, source, granted_by)
            SELECT DISTINCT p.id, gm.role_id, CURRENT_DATE, 'oidc', 'system'
            FROM principal p
            CROSS JOIN LATERAL jsonb_array_elements_text(
                CASE WHEN jsonb_typeof(p.oidc_groups) = 'array' THEN p.oidc_groups
                     ELSE '[]'::jsonb END
            ) g
            JOIN group_mapping gm ON gm.oidc_group = g
            WHERE p.active AND p.merged_into IS NULL AND g NOT LIKE 'vote:%'
              AND gm.role_id <> :member
              AND NOT EXISTS (
                  SELECT 1 FROM team_membership m
                  WHERE m.principal_id = p.id AND m.role_id = gm.role_id
              )
            """
        ),
        {"member": member_role},
    )

    _free_boards(conn, today, slugs)

    # Each reference to a Gremium points to its team (same id, spec 003513).
    _repoint(conn, "gremium", "team")
    left = conn.execute(
        sa.text(
            "SELECT DISTINCT con.conrelid::regclass::text FROM pg_constraint con "
            "WHERE con.contype = 'f' AND con.confrelid = to_regclass('gremium')"
        )
    ).scalars()
    stray = sorted(set(left) - _FROZEN)
    if stray:
        raise RuntimeError(f"foreign keys to gremium left: {stray}")
    if legacy:
        op.execute("ALTER TABLE team DROP COLUMN gremium_id")
    for ddl in _RENAME:
        op.execute(ddl)


#: The roles that the migration makes of the entry roles of a board (spec 003588).
_BOARD_LEVELS: tuple[str, ...] = ("read", "edit", "manage")
_BOARD_RANK = {level: n for n, level in enumerate(_BOARD_LEVELS)}
_FREE_ROLES: dict[str, tuple[str, tuple[str, str], set[str]]] = {
    "read": ("lesen", ("Lesen", "Read"), {"team.view", "todo.read"}),
    "edit": ("bearbeiten", ("Bearbeiten", "Edit"), {"team.view", "todo.read", "todo.write"}),
    "manage": (
        "verwalten",
        ("Verwalten", "Manage"),
        {"team.view", "todo.read", "todo.write", "todo.configure", "team.manage", "team.roles"},
    ),
}
_BOARD_ROLES: dict[str, tuple[str, tuple[str, str], set[str]]] = {
    "read": ("board-lesen", ("Board: Lesen", "Board: Read"), {"todo.read"}),
    "edit": ("board-bearbeiten", ("Board: Bearbeiten", "Board: Edit"), {"todo.read", "todo.write"}),
    "manage": (
        "board-verwalten",
        ("Board: Verwalten", "Board: Manage"),
        {"todo.read", "todo.write", "todo.configure"},
    ),
}


def _entry_persons(conn: sa.Connection, board_id: uuid.UUID) -> dict[uuid.UUID, tuple[str, date]]:
    """The best entry role of each person on a board, with the day of the entry.

    A team entry stands for the members of the team on the day of the migration.
    """
    best: dict[uuid.UUID, tuple[str, date]] = {}
    entries = conn.execute(
        sa.text(
            "SELECT team_id, principal_id, role, CAST(created_at AS date) "
            "FROM todo_board_entry WHERE board_id = :b"
        ),
        {"b": board_id},
    ).all()
    for team_id, pid, level, day in entries:
        persons = (
            [pid]
            if pid is not None
            else conn.execute(
                sa.text(
                    "SELECT DISTINCT m.principal_id FROM team_membership m "
                    "JOIN team_role r ON r.id = m.role_id JOIN principal p "
                    "ON p.id = m.principal_id WHERE r.team_id = :t AND p.active "
                    "AND p.merged_into IS NULL AND m.valid_from <= CURRENT_DATE AND "
                    "(m.valid_until IS NULL OR m.valid_until >= CURRENT_DATE)"
                ),
                {"t": team_id},
            )
            .scalars()
            .all()
        )
        for person in persons:
            if person not in best or _BOARD_RANK[level] > _BOARD_RANK[best[person][0]]:
                best[person] = (level, day)
    return best


def _make_roles(
    conn: sa.Connection,
    team_id: uuid.UUID,
    levels: set[str],
    shapes: dict[str, tuple[str, tuple[str, str], set[str]]],
) -> dict[str, uuid.UUID]:
    return {
        level: _insert_role(
            conn,
            team_id,
            shapes[level][0],
            {"de": shapes[level][1][0], "en": shapes[level][1][1]},
            "manual",
            shapes[level][2],
        )
        for level in _BOARD_LEVELS
        if level in levels
    }


def _held_permissions(conn: sa.Connection, team_id: uuid.UUID, person: uuid.UUID) -> set[str]:
    return set(
        conn.execute(
            sa.text(
                "SELECT rp.permission FROM team_membership m "
                "JOIN team_role r ON r.id = m.role_id "
                "JOIN team_role_permission rp ON rp.role_id = r.id "
                "WHERE r.team_id = :t AND m.principal_id = :p AND m.valid_from <= CURRENT_DATE "
                "AND (m.valid_until IS NULL OR m.valid_until >= CURRENT_DATE)"
            ),
            {"t": team_id, "p": person},
        )
        .scalars()
        .all()
    )


def _free_boards(conn: sa.Connection, today: date, slugs: _Slugs) -> None:
    """Make a team of each free board and roles of the board entries (spec 003588)."""
    if "archived_at" in {c["name"] for c in sa.inspect(conn).get_columns("todo_board")}:
        _free_boards_to_teams(conn, slugs)
    op.execute("DROP TABLE IF EXISTS todo_board_entry")
    op.execute("ALTER TABLE todo_board DROP COLUMN IF EXISTS archived_at")
    op.execute("ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_kind")
    op.execute("ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_owner")
    op.execute(
        "ALTER TABLE todo_board ADD CONSTRAINT ck_todo_board_kind "
        "CHECK (kind IN ('team', 'personal'))"
    )
    op.execute(
        "ALTER TABLE todo_board ADD CONSTRAINT ck_todo_board_owner CHECK ("
        "(kind = 'team' AND team_id IS NOT NULL AND owner_id IS NULL) OR "
        "(kind = 'personal' AND owner_id IS NOT NULL AND team_id IS NULL))"
    )
    del today


def _free_boards_to_teams(conn: sa.Connection, slugs: _Slugs) -> None:
    """Move the rows of the free boards and of the entries (spec 003588).

    A fresh database has the new board shape from 0001 and no rows: it skips this.
    """
    boards = conn.execute(
        sa.text(
            "SELECT id, name, archived_at FROM todo_board WHERE kind = 'free' ORDER BY created_at"
        )
    ).all()
    for bid, name, archived_at in boards:
        tid = uuid.uuid4()
        conn.execute(
            sa.text(
                "INSERT INTO team (id, name, slug, features, archived_at) "
                "VALUES (:id, :n, :s, '{board}', :a)"
            ),
            {"id": tid, "n": name, "s": slugs.take(name), "a": archived_at},
        )
        roles = _make_roles(conn, tid, set(_BOARD_LEVELS), _FREE_ROLES)
        for person, (level, day) in _entry_persons(conn, bid).items():
            _member(conn, person, roles[level], "manual", day)
        conn.execute(
            sa.text(
                "UPDATE todo_board SET kind = 'team', team_id = :t, archived_at = NULL "
                "WHERE id = :b"
            ),
            {"t": tid, "b": bid},
        )
        conn.execute(
            sa.text(
                "INSERT INTO team_id_alias (old_id, team_id) VALUES (:b, :t) ON CONFLICT DO NOTHING"
            ),
            {"b": bid, "t": tid},
        )
    # Entries on the board of a team -> roles "Board: ..." of that team.
    for bid, tid in conn.execute(
        sa.text(
            "SELECT b.id, b.team_id FROM todo_board b WHERE b.kind = 'team' AND b.id NOT IN "
            "(SELECT old_id FROM team_id_alias) AND EXISTS "
            "(SELECT 1 FROM todo_board_entry e WHERE e.board_id = b.id)"
        )
    ).all():
        wanted = {
            person: (level, day)
            for person, (level, day) in _entry_persons(conn, bid).items()
            if not _BOARD_ROLES[level][2] <= _held_permissions(conn, tid, person)
        }
        roles = _make_roles(conn, tid, {level for level, _ in wanted.values()}, _BOARD_ROLES)
        for person, (level, day) in wanted.items():
            _member(conn, person, roles[level], "manual", day)


def _board_entries_back(conn: sa.Connection) -> None:
    """Make the table of board entries again from the board roles on the downgrade (spec 003588)."""
    for ddl in (
        "ALTER TABLE todo_board ADD COLUMN archived_at timestamptz",
        "ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_kind",
        "ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_owner",
        "ALTER TABLE todo_board ADD CONSTRAINT ck_todo_board_kind "
        "CHECK (kind IN ('team', 'personal', 'free'))",
        "ALTER TABLE todo_board ADD CONSTRAINT ck_todo_board_owner CHECK ("
        "(kind = 'team' AND team_id IS NOT NULL AND owner_id IS NULL) OR "
        "(kind = 'personal' AND owner_id IS NOT NULL AND team_id IS NULL) OR "
        "(kind = 'free' AND team_id IS NULL AND owner_id IS NULL))",
        """
        CREATE TABLE todo_board_entry (
            id uuid CONSTRAINT pk_todo_board_entry PRIMARY KEY DEFAULT gen_random_uuid(),
            board_id uuid NOT NULL CONSTRAINT fk_todo_board_entry_board_id_todo_board
                REFERENCES todo_board (id) ON DELETE CASCADE,
            team_id uuid CONSTRAINT fk_todo_board_entry_team_id_team
                REFERENCES team (id) ON DELETE CASCADE,
            principal_id uuid CONSTRAINT fk_todo_board_entry_principal_id_principal
                REFERENCES principal (id) ON DELETE CASCADE,
            role text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_todo_board_entry_role CHECK (role IN ('read', 'edit', 'manage')),
            CONSTRAINT ck_todo_board_entry_target
                CHECK ((team_id IS NULL) <> (principal_id IS NULL))
        )
        """,
        "CREATE UNIQUE INDEX uq_todo_board_entry_team ON todo_board_entry (board_id, team_id) "
        "WHERE team_id IS NOT NULL",
        "CREATE UNIQUE INDEX uq_todo_board_entry_principal "
        "ON todo_board_entry (board_id, principal_id) WHERE principal_id IS NOT NULL",
        "CREATE INDEX ix_todo_board_entry_team_id ON todo_board_entry (team_id)",
        "CREATE INDEX ix_todo_board_entry_principal_id ON todo_board_entry (principal_id)",
    ):
        op.execute(ddl)
    levels = {
        **{shape[0]: level for level, shape in _FREE_ROLES.items()},
        **{shape[0]: level for level, shape in _BOARD_ROLES.items()},
    }
    rows = conn.execute(
        sa.text(
            "SELECT b.id, r.key, m.principal_id, m.valid_from FROM todo_board b "
            "JOIN team_role r ON r.team_id = b.team_id "
            "JOIN team_membership m ON m.role_id = r.id "
            "WHERE b.kind = 'team' AND r.key = ANY(:keys) "
            "AND (m.valid_until IS NULL OR m.valid_until >= CURRENT_DATE)"
        ),
        {"keys": list(levels)},
    ).all()
    best: dict[tuple[uuid.UUID, uuid.UUID], tuple[str, date]] = {}
    for board, key, person, day in rows:
        level = levels[key]
        old = best.get((board, person))
        if old is None or _BOARD_RANK[level] > _BOARD_RANK[old[0]]:
            best[(board, person)] = (level, day)
    for (board, person), (level, day) in best.items():
        conn.execute(
            sa.text(
                "INSERT INTO todo_board_entry (board_id, principal_id, role, created_at) "
                "VALUES (:b, :p, :r, :d)"
            ),
            {"b": board, "p": person, "r": level, "d": day},
        )


def _gremien_back(conn: sa.Connection) -> None:
    """Give each team with meeting settings its row of ``gremium`` back (spec 003513).

    The references to a Gremium point to ``gremium`` again, ``team_info`` goes back into
    ``gremium_info`` and ``team.gremium_id`` comes back for the rest of the downgrade.
    """
    for ddl in _RENAME_BACK:
        op.execute(ddl)
    op.execute("ALTER TABLE team ADD COLUMN gremium_id UUID")
    op.execute("ALTER TABLE team ADD CONSTRAINT uq_team_gremium_id UNIQUE (gremium_id)")
    op.execute(
        "ALTER TABLE team ADD CONSTRAINT fk_team_gremium_id_gremium FOREIGN KEY (gremium_id) "
        "REFERENCES gremium (id) ON DELETE CASCADE"
    )
    for table, column, _rule in _GREMIUM_FKS:
        op.execute(
            f"INSERT INTO gremium (id, name, slug) "
            f"SELECT t.id, COALESCE(t.name, ''), COALESCE(t.slug, t.id::text) FROM team t "
            f'WHERE t.id IN (SELECT "{column}" FROM "{table}") ON CONFLICT DO NOTHING'
        )
    _repoint(conn, "team", "gremium")
    op.execute(
        """
        INSERT INTO gremium_info (gremium_id, body_md, links, version, updated_at, updated_by)
        SELECT ti.team_id, ti.body_md, ti.links, ti.version, ti.updated_at, ti.updated_by
        FROM team_info ti JOIN gremium g ON g.id = ti.team_id
        ON CONFLICT (gremium_id) DO UPDATE SET body_md = EXCLUDED.body_md,
            links = EXCLUDED.links, version = EXCLUDED.version,
            updated_at = EXCLUDED.updated_at, updated_by = EXCLUDED.updated_by
        """
    )
    op.execute("UPDATE team SET gremium_id = id WHERE id IN (SELECT id FROM gremium)")


def _root_team_back(conn: sa.Connection) -> None:
    """Take the root team out of the old model and lose no row (spec 003712).

    A child team of the root team becomes a team without a parent. A root team that a
    board, an Event or a different row refers to stays as a team without a member, with
    these rows. A root team that no row uses goes.
    """
    op.execute(
        "UPDATE team SET parent_id = NULL WHERE parent_id IN (SELECT id FROM team WHERE is_root)"
    )
    used = any(
        conn.execute(
            sa.text(
                f'SELECT 1 FROM "{table}" WHERE "{column}" IN '
                "(SELECT id FROM team WHERE is_root) LIMIT 1"
            )
        ).first()
        for table, column in _team_fks(conn)
        if table != "team_id_alias"
    )
    if used:
        op.execute("UPDATE team SET name = COALESCE(name, 'Organisation') WHERE is_root")
    else:
        op.execute("DELETE FROM team WHERE is_root")


def downgrade() -> None:
    """Drop the organisation model and give the old rows their old shape."""
    conn = op.get_bind()
    _gremien_back(conn)
    _board_entries_back(conn)
    for ddl in (
        "ALTER TABLE team DROP CONSTRAINT IF EXISTS fk_team_chair_role_id",
        "ALTER TABLE gremium DROP CONSTRAINT IF EXISTS fk_gremium_chair_role_id_gremium_role",
        "UPDATE gremium SET chair_role_id = NULL "
        "WHERE chair_role_id NOT IN (SELECT id FROM gremium_role)",
        "DROP TABLE oidc_mapping",
        "DROP TABLE team_membership_represents",
        "DROP TABLE team_membership",
        "DROP TABLE team_role_permission",
        "DROP TABLE team_role",
    ):
        op.execute(ddl)
    op.execute(
        "ALTER TABLE gremium ADD CONSTRAINT fk_gremium_chair_role_id_gremium_role "
        "FOREIGN KEY (chair_role_id) REFERENCES gremium_role (id) ON DELETE SET NULL"
    )
    # Board teams back to free boards.
    op.execute(
        """
        UPDATE todo_board b SET kind = 'free', team_id = NULL, archived_at = t.archived_at
        FROM team_id_alias a, team t
        WHERE a.old_id = b.id AND a.team_id = b.team_id AND t.id = a.team_id
        """
    )
    op.execute(
        "DELETE FROM team t USING team_id_alias a, todo_board b "
        "WHERE a.team_id = t.id AND a.old_id = b.id"
    )
    fks = [fk for fk in _team_fks(conn) if fk != ("team_id_alias", "team_id")]
    # The own team of each Gremium gets its old id back; a Gremium that came after the
    # upgrade gets a new id for its own team, so its board stays.
    owns = conn.execute(
        sa.text(
            "SELECT a.old_id, a.team_id FROM team_id_alias a JOIN gremium g ON g.id = a.team_id"
        )
    ).all()
    owns += [
        (uuid.uuid4(), gid)
        for gid in conn.execute(
            sa.text(
                "SELECT g.id FROM gremium g JOIN team t ON t.id = g.id "
                "WHERE NOT EXISTS (SELECT 1 FROM team_id_alias a WHERE a.team_id = g.id)"
            )
        ).scalars()
    ]
    for old, gid in owns:
        conn.execute(sa.text("UPDATE team SET gremium_id = NULL WHERE id = :g"), {"g": gid})
        conn.execute(
            sa.text(
                "INSERT INTO team (id, created_at, gremium_id) "
                "SELECT :o, created_at, :g FROM team WHERE id = :g"
            ),
            {"o": old, "g": gid},
        )
        for table, column in fks:
            conn.execute(
                sa.text(f'UPDATE "{table}" SET "{column}" = :old WHERE "{column}" = :new'),
                {"new": gid, "old": old},
            )
    op.execute("DELETE FROM team t USING gremium g WHERE g.id = t.id")
    op.execute(
        "INSERT INTO team (gremium_id) SELECT g.id FROM gremium g "
        "WHERE NOT EXISTS (SELECT 1 FROM team t WHERE t.gremium_id = g.id)"
    )
    op.execute("UPDATE team SET name = NULL WHERE gremium_id IS NOT NULL")
    _root_team_back(conn)
    op.execute("DROP TABLE team_id_alias")
    op.execute("DROP INDEX uq_team_root")
    op.execute(
        """
        ALTER TABLE team
            DROP CONSTRAINT uq_team_slug,
            DROP CONSTRAINT fk_team_cd_variant_id_cd_variant,
            DROP CONSTRAINT ck_team_root_parent,
            DROP CONSTRAINT ck_team_features,
            DROP CONSTRAINT ck_team_substitutes_need_meetings,
            DROP COLUMN slug,
            DROP COLUMN is_root,
            DROP COLUMN features,
            DROP COLUMN chair_role_id,
            DROP COLUMN default_lang,
            DROP COLUMN cd_variant_id,
            DROP COLUMN archived_at,
            ADD CONSTRAINT ck_team_name CHECK ((gremium_id IS NULL) <> (name IS NULL)),
            ADD CONSTRAINT ck_team_inherent_root CHECK (gremium_id IS NULL OR parent_id IS NULL)
        """
    )
