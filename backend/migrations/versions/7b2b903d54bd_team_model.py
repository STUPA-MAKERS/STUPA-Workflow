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
Revises: 8c82b18747ce
Create Date: 2026-12-15 12:00:00.000000
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op

revision: str = "7b2b903d54bd"
down_revision: str | None = "8c82b18747ce"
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
    """Hand out unique slugs; a collision gets a number suffix (spec 003531)."""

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


def _today(conn: sa.Connection) -> date:
    return conn.execute(sa.text("SELECT CURRENT_DATE")).scalar_one()


def upgrade() -> None:
    """Build the organisation model and take the rows of the old model into it."""
    _create_tables()
    conn = op.get_bind()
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
        own = conn.execute(
            sa.text("SELECT id FROM team WHERE gremium_id = :g"), {"g": gid}
        ).scalar()
        if own is not None:
            conn.execute(sa.text("UPDATE team SET gremium_id = NULL WHERE id = :t"), {"t": own})
        conn.execute(
            sa.text(
                "INSERT INTO team (id, name, slug, features, default_lang, cd_variant_id, "
                "gremium_id) VALUES (:id, :name, :slug, :f, :lang, :cd, :id)"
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
            "SELECT id, name FROM team WHERE gremium_id IS NULL AND NOT is_root ORDER BY created_at"
        )
    ).all():
        conn.execute(
            sa.text("UPDATE team SET slug = :s, features = '{board,info,calendar}' WHERE id = :t"),
            {"s": slugs.take(name or "team"), "t": tid},
        )

    # Global roles -> roles of the root team (same ids).
    admin_role: uuid.UUID | None = None
    member_role: uuid.UUID | None = None
    for rid, key, names in conn.execute(sa.text("SELECT id, key, name_i18n FROM role")).all():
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
            new = set()
            member_role = rid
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
    # The Vorsitz role of a Gremium is a role of its team (same ids, spec 003381). The
    # constraint keeps its name, which the models and the baseline downgrade use.
    op.execute(
        "ALTER TABLE gremium DROP CONSTRAINT IF EXISTS fk_gremium_chair_role_id_gremium_role"
    )
    op.execute(
        "ALTER TABLE gremium ADD CONSTRAINT fk_gremium_chair_role_id_gremium_role "
        "FOREIGN KEY (chair_role_id) REFERENCES team_role (id) ON DELETE SET NULL"
    )

    # Gremium memberships (from the IdP) -> memberships with the source oidc.
    for pid, role_id in conn.execute(
        sa.text("SELECT principal_id, gremium_role_id FROM gremium_membership")
    ).all():
        _member(conn, pid, role_id, "oidc", today)

    # Substitute pool -> role vertretung with represented members.
    pools: dict[tuple[uuid.UUID, uuid.UUID], list[tuple[uuid.UUID | None, date]]] = {}
    for gid, member, sub, created in conn.execute(
        sa.text(
            "SELECT gremium_id, member_principal_id, substitute_principal_id, "
            "created_at::date FROM delegation_substitute"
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
        conn.execute(sa.text("SELECT id FROM team WHERE gremium_id IS NULL AND NOT is_root"))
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
            sa.text("SELECT principal_id, role FROM team_member WHERE team_id = :t"), {"t": tid}
        ).all():
            _member(conn, pid, lead if role == "manager" else member, "manual", today)

    # Bootstrap assignments -> memberships with the source bootstrap (not for member).
    for pid, rid in conn.execute(
        sa.text("SELECT principal_id, role_id FROM role_assignment")
    ).all():
        if rid != member_role:
            _member(conn, pid, rid, "bootstrap", today)

    # Group mappings -> OIDC mappings.
    op.execute(
        f"""
        INSERT INTO oidc_mapping (oidc_group, role_id)
        SELECT DISTINCT oidc_group, role_id FROM group_mapping
        WHERE role_id <> '{member_role}' AND oidc_group NOT LIKE 'vote:%'
        ON CONFLICT DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO oidc_mapping (oidc_group, role_id)
        SELECT DISTINCT oidc_group, gremium_role_id FROM gremium_role_mapping
        ON CONFLICT DO NOTHING
        """
    )
    for gid, group in conn.execute(
        sa.text("SELECT gremium_id, oidc_group FROM gremium_membership_mapping")
    ).all():
        role = member_of.get(gid)
        if role is not None:
            conn.execute(
                sa.text(
                    "INSERT INTO oidc_mapping (oidc_group, role_id) VALUES (:g, :r) "
                    "ON CONFLICT DO NOTHING"
                ),
                {"g": group, "r": role},
            )

    # Global roles from the groups of today -> memberships with the source oidc.
    op.execute(
        f"""
        INSERT INTO team_membership (principal_id, role_id, valid_from, source, granted_by)
        SELECT DISTINCT p.id, gm.role_id, CURRENT_DATE, 'oidc', 'system'
        FROM principal p
        CROSS JOIN LATERAL jsonb_array_elements_text(COALESCE(p.oidc_groups, '[]'::jsonb)) g
        JOIN group_mapping gm ON gm.oidc_group = g
        WHERE p.active AND p.merged_into IS NULL AND g NOT LIKE 'vote:%'
          AND gm.role_id <> '{member_role}'
          AND NOT EXISTS (
              SELECT 1 FROM team_membership m
              WHERE m.principal_id = p.id AND m.role_id = gm.role_id
          )
        """
    )

    _free_boards(conn, today, slugs)


def _free_boards(conn: sa.Connection, today: date, slugs: _Slugs) -> None:
    """Make a team with only the feature board of each free board (spec 003588)."""
    boards = conn.execute(
        sa.text("SELECT id, name FROM todo_board WHERE kind = 'free' ORDER BY created_at")
    ).all()
    for bid, name in boards:
        tid = uuid.uuid4()
        conn.execute(
            sa.text("INSERT INTO team (id, name, slug, features) VALUES (:id, :n, :s, '{board}')"),
            {"id": tid, "n": name, "s": slugs.take(name)},
        )
        perms = {
            "manage": {
                "team.view",
                "todo.read",
                "todo.write",
                "todo.configure",
                "team.manage",
                "team.roles",
            },
            "edit": {"team.view", "todo.read", "todo.write"},
            "read": {"team.view", "todo.read"},
        }
        names = {
            "manage": ("leitung", LEITUNG),
            "edit": ("mitglied", MITGLIED),
            "read": ("lesen", ("Lesen", "Read")),
        }
        roles = {
            level: _insert_role(
                conn,
                tid,
                names[level][0],
                {"de": names[level][1][0], "en": names[level][1][1]},
                "manual",
                perms[level],
            )
            for level in ("manage", "edit", "read")
        }
        rank = {"read": 0, "edit": 1, "manage": 2}
        best: dict[uuid.UUID, str] = {}
        entries = conn.execute(
            sa.text("SELECT team_id, principal_id, role FROM todo_board_entry WHERE board_id = :b"),
            {"b": bid},
        ).all()
        for team_id, pid, level in entries:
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
                if person not in best or rank[level] > rank[best[person]]:
                    best[person] = level
        for person, level in best.items():
            _member(conn, person, roles[level], "manual", today)
        conn.execute(
            sa.text("UPDATE todo_board SET kind = 'team', team_id = :t WHERE id = :b"),
            {"t": tid, "b": bid},
        )
        conn.execute(
            sa.text(
                "INSERT INTO team_id_alias (old_id, team_id) VALUES (:b, :t) ON CONFLICT DO NOTHING"
            ),
            {"b": bid, "t": tid},
        )


def downgrade() -> None:
    """Drop the organisation model and give the old rows their old shape."""
    conn = op.get_bind()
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
        UPDATE todo_board b SET kind = 'free', team_id = NULL
        FROM team_id_alias a WHERE a.old_id = b.id AND a.team_id = b.team_id
        """
    )
    op.execute(
        "DELETE FROM team t USING team_id_alias a, todo_board b "
        "WHERE a.team_id = t.id AND a.old_id = b.id"
    )
    fks = [fk for fk in _team_fks(conn) if fk != ("team_id_alias", "team_id")]
    # The own team of each Gremium gets its old id back.
    for old, gid in conn.execute(
        sa.text(
            "SELECT a.old_id, a.team_id FROM team_id_alias a JOIN gremium g ON g.id = a.team_id"
        )
    ).all():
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
    op.execute("DELETE FROM team WHERE is_root")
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
