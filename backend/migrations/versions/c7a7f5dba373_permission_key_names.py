"""Each stored permission key gets its new name (spec 003596).

Revision ID: c7a7f5dba373
Revises: 2aeaa5a457ec
Create Date: 2026-12-17

The upgrade replaces each old key of ``KEYS`` with its new key (spec 003593) in:

- ``team_role_permission.permission``,
- the ``ref`` of each recipient of the kind ``permission`` in the JSON of each state and
  each transition and in each flow ``snapshot`` of ``config_revision``; a ``ref`` with a
  key that the team model joined or split (spec 003562) gets the keys of today, one
  recipient per key,
- the key ``admin.perm.<key>`` of each override in ``ui_translation``, and by the same
  pattern the key ``admin.teamPerm.<key>``.

``audit.read`` and ``audit.verify`` both become ``org.audit.view`` (spec 003594): a role
holds it once, and of two overrides in one language the one of ``audit.read`` stays. The
role ``admin`` of the root team gets ``org.admin.staff.manage``, the one new key that it
holds without a person who gives it (spec 003539). A row of ``team_role_permission`` with
a key that the catalogue does not hold goes (spec 003537).

The audit log stays as it is (spec 000183): an old entry keeps its old key.

The downgrade gives each key its old name. ``org.audit.view`` becomes ``audit.read``, and
a role that holds it also gets ``audit.verify``, so no person loses the chain check. A
row with a staff key goes, because the old catalogue has no such key. A row that the
upgrade deleted does not come back.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "c7a7f5dba373"
down_revision: str | Sequence[str] | None = "2aeaa5a457ec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: Old key -> new key, the table of spec 003596.
KEYS: tuple[tuple[str, str], ...] = (
    ("team.roles", "team.role.manage"),
    ("info.write", "team.info.edit"),
    ("members.notify", "team.member.notify"),
    ("meeting.view", "team.meeting.view"),
    ("agenda.write", "team.meeting.edit"),
    ("session.manage", "team.meeting.run"),
    ("meeting.delete_finalized", "team.meeting.delete_final"),
    ("vote.manage", "team.vote.run"),
    ("vote.cast", "team.vote.cast"),
    ("protocol.write", "team.protocol.edit"),
    ("protocol.finalize", "team.protocol.finalize"),
    ("todo.read", "team.board.view"),
    ("todo.write", "team.board.edit"),
    ("todo.configure", "team.board.configure"),
    ("delegation.substitute", "team.vote.substitute"),
    ("application.read", "org.application.view"),
    ("application.read_all", "org.application.view_all"),
    ("application.transition", "org.application.status.change"),
    ("application.force_status", "org.application.status.force"),
    ("application.record_decision", "org.application.decision.record"),
    ("application.amend_decision", "org.application.decision.amend"),
    ("application.manage", "org.application.edit"),
    ("application.edit_any", "org.application.edit_locked"),
    ("application.delete", "org.application.delete"),
    ("application.archive", "org.application.archive"),
    ("application.create_on_behalf", "org.application.create_on_behalf"),
    ("application.change_type", "org.application.type.change"),
    ("application.export", "org.application.export"),
    ("budget.view", "org.finance.budget.view"),
    ("budget.structure", "org.finance.budget.configure"),
    ("budget.book", "org.finance.booking.manage"),
    ("budget.plan.set_state", "org.finance.plan.manage"),
    ("finance.export", "org.finance.export"),
    ("order.manage", "org.finance.order.manage"),
    ("invoice.manage", "org.finance.invoice.manage"),
    ("calendar.manage", "org.calendar.manage"),
    ("calendar.publish", "org.calendar.publish"),
    ("document.view", "org.document.view"),
    ("document.manage", "org.document.manage"),
    ("graph.view", "org.graph.view"),
    ("paperless.use", "org.integration.paperless.use"),
    ("pretix.use", "org.integration.pretix.use"),
    ("mcp.use", "org.integration.mcp.use"),
    ("admin.site", "org.admin.site.manage"),
    ("admin.features", "org.admin.feature.manage"),
    ("admin.translations", "org.admin.translation.manage"),
    ("admin.teams", "org.admin.team.manage"),
    ("admin.roles", "org.admin.role.manage"),
    ("admin.offices", "org.admin.office.assign"),
    ("admin.users", "org.admin.user.manage"),
    ("admin.users.merge", "org.admin.user.merge"),
    ("admin.users.revoke_groups", "org.admin.user.revoke_groups"),
    ("admin.types", "org.admin.type.manage"),
    ("admin.types_delete", "org.admin.type.delete"),
    ("form.configure", "org.admin.form.manage"),
    ("flow.configure", "org.admin.flow.manage"),
    ("admin.statuses", "org.admin.status.manage"),
    ("admin.deadlines", "org.admin.deadline.manage"),
    ("admin.cd_variants", "org.admin.cd_variant.manage"),
    ("admin.documents", "org.admin.doc_template.manage"),
    ("admin.integrations", "org.admin.integration.manage"),
    ("admin.calendars", "org.admin.calendar.manage"),
    ("admin.notifications", "org.admin.notification.manage"),
    ("webhook.manage", "org.admin.webhook.manage"),
    ("audit.read", "org.audit.view"),
    ("audit.verify", "org.audit.view"),
    ("audit.revert", "org.audit.revert"),
    ("privacy.erase", "org.privacy.erase"),
    ("privacy.export", "org.privacy.export"),
    ("admin.privacy", "org.admin.privacy.manage"),
    ("backup.manage", "org.backup.manage"),
)

#: The keys of the catalogue whose name did not change, and the keys that are new.
_SAME: tuple[str, ...] = ("team.view",)
_STAFF: tuple[str, ...] = (
    "org.staff.absence.view",
    "org.staff.approve",
    "org.staff.manage",
    "org.admin.staff.manage",
)
#: The one new key that the role ``admin`` of the root team holds by itself (spec 003539).
_ADMIN_NEW = "org.admin.staff.manage"

_FORWARD: Mapping[str, str] = dict(KEYS)
#: New key -> old key. Two old keys have the new key ``org.audit.view``: ``audit.read``
#: is the old name, and ``_AUDIT_EXTRA`` is the second old key of its holder.
_BACKWARD: Mapping[str, str] = {new: old for old, new in KEYS if old != "audit.verify"}
_AUDIT_NEW = "org.audit.view"
_AUDIT_EXTRA = "audit.verify"

#: The families of UI texts that hold the name of a permission by its key.
_UI_PREFIXES: tuple[str, ...] = ("admin.perm.", "admin.teamPerm.")

#: The JSON columns that hold a recipient: (table, JSON column, filter).
_JSON_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("state", "config", ""),
    ("transition", "actions", ""),
    ("config_revision", "snapshot", "entity_type = 'flow'"),
)
#: The update guard of an append-only table whose stored keys change.
_APPEND_ONLY = {"config_revision": "trg_config_revision_no_update"}


#: The keys that the migration of the team model joined or split (spec 003562), each
#: with its keys before this rename. A role got these keys there, but a recipient of
#: the kind ``permission`` in a flow still names the key of before. Without this table
#: such a recipient names a key that no role holds, and its mail goes to nobody.
_OLDER: Mapping[str, tuple[str, ...]] = {
    "admin.gremien": ("admin.teams",),
    "admin.group_mappings": ("admin.roles",),
    "gremien.gremium_roles": ("team.roles",),
    "admin.delegations": ("admin.offices",),
    "admin.order_statuses": ("admin.statuses",),
    "admin.event_statuses": ("admin.statuses",),
    "admin.paperless": ("admin.integrations",),
    "admin.pretix": ("admin.integrations",),
    "admin.mollie": ("admin.integrations",),
    "admin.link_hosts": ("admin.integrations",),
    "privacy.manage": ("privacy.erase", "privacy.export", "admin.privacy"),
    "team.manage": ("team.roles", "info.write"),
    "gremium.view_all": ("team.view",),
    "team.view_all": ("team.view",),
    "meeting.view_all": ("meeting.view",),
    "meeting.edit_all": ("meeting.view", "agenda.write"),
    "todo.read_all": ("todo.read",),
    "todo.all": ("todo.read", "todo.write"),
}


def _is_permission(value: Any) -> bool:
    """Tell if a JSON value is a recipient of the kind ``permission`` with a key."""
    return (
        isinstance(value, dict)
        and value.get("kind") == "permission"
        and isinstance(value.get("ref"), str)
    )


def _new_refs(
    ref: str, names: Mapping[str, str], older: Mapping[str, tuple[str, ...]]
) -> list[str]:
    """Return the keys of today for the key of a recipient: several for a split key."""
    return [names.get(key, key) for key in older.get(ref, (ref,))]


def _walk(
    value: Any, names: Mapping[str, str], older: Mapping[str, tuple[str, ...]] | None = None
) -> Any:
    """Rename the ``ref`` of each recipient of the kind ``permission`` in a JSON value.

    With ``older``, a key that the team model joined or split maps to its keys of today
    first. A recipient in a list becomes one recipient per key of a split key, and a
    recipient that the list then holds twice stays once. A recipient outside a list
    takes the first key.
    """
    split = older or {}
    if isinstance(value, dict):
        out = {k: _walk(v, names, older) for k, v in value.items()}
        if _is_permission(out):
            out["ref"] = _new_refs(out["ref"], names, split)[0]
        return out
    if isinstance(value, list):
        items = [
            renamed
            for item in value
            for renamed in (
                [{**item, "ref": ref} for ref in _new_refs(item["ref"], names, split)]
                if _is_permission(item)
                else [_walk(item, names, older)]
            )
        ]
        return [
            item for i, item in enumerate(items) if not (_is_permission(item) and item in items[:i])
        ]
    return value


def _has_column(bind: sa.Connection, table: str, column: str) -> bool:
    inspector = sa.inspect(bind)
    if not inspector.has_table(table):
        return False
    return column in {c["name"] for c in inspector.get_columns(table)}


def _rename_refs(
    names: Mapping[str, str], older: Mapping[str, tuple[str, ...]] | None = None
) -> None:
    """Rename the recipients by permission in each flow and each flow snapshot."""
    bind = op.get_bind()
    for table, column, where in _JSON_COLUMNS:
        if not _has_column(bind, table, column):
            continue
        clause = f" AND {where}" if where else ""
        rows = bind.execute(
            sa.text(f"SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL{clause}")
        ).all()
        changed = [(key, new) for key, old in rows if (new := _walk(old, names, older)) != old]
        if not changed:
            continue
        guard = _APPEND_ONLY.get(table)
        if guard:
            op.execute(f"ALTER TABLE {table} DISABLE TRIGGER {guard}")
        for key, new in changed:
            bind.execute(
                sa.text(f"UPDATE {table} SET {column} = CAST(:v AS jsonb) WHERE id = :k"),
                {"v": json.dumps(new), "k": key},
            )
        if guard:
            op.execute(f"ALTER TABLE {table} ENABLE TRIGGER {guard}")


def _rename_role_keys(pairs: Sequence[tuple[str, str]]) -> None:
    """Rename the keys of the roles; a role that gets one key twice keeps one row."""
    bind = op.get_bind()
    for old, new in pairs:
        bind.execute(
            sa.text(
                "DELETE FROM team_role_permission p WHERE p.permission = :old AND EXISTS ("
                "SELECT 1 FROM team_role_permission q "
                "WHERE q.role_id = p.role_id AND q.permission = :new)"
            ),
            {"old": old, "new": new},
        )
        bind.execute(
            sa.text("UPDATE team_role_permission SET permission = :new WHERE permission = :old"),
            {"old": old, "new": new},
        )


def _rename_overrides(pairs: Sequence[tuple[str, str]]) -> None:
    """Rename the overrides of the names; where the new key has one, the old one goes."""
    bind = op.get_bind()
    for prefix in _UI_PREFIXES:
        for old, new in pairs:
            names = {"old": prefix + old, "new": prefix + new}
            bind.execute(
                sa.text(
                    "DELETE FROM ui_translation o WHERE o.key = :old AND EXISTS ("
                    "SELECT 1 FROM ui_translation n WHERE n.locale = o.locale AND n.key = :new)"
                ),
                names,
            )
            bind.execute(sa.text("UPDATE ui_translation SET key = :new WHERE key = :old"), names)


def _keep_only(keys: Sequence[str]) -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM team_role_permission WHERE permission NOT IN :keys").bindparams(
            sa.bindparam("keys", expanding=True)
        ),
        {"keys": list(keys)},
    )


def upgrade() -> None:
    """Give each stored key its new name (spec 003596)."""
    # ``audit.read`` goes first, so its override wins over the one of ``audit.verify``.
    _rename_role_keys(KEYS)
    _rename_overrides(KEYS)
    _rename_refs(_FORWARD, _OLDER)
    _keep_only([*_SAME, *_STAFF, *(new for _, new in KEYS)])
    op.get_bind().execute(
        sa.text(
            "INSERT INTO team_role_permission (role_id, permission) "
            "SELECT r.id, :key FROM team_role r JOIN team t ON t.id = r.team_id "
            "WHERE t.is_root AND r.key = 'admin' ON CONFLICT DO NOTHING"
        ),
        {"key": _ADMIN_NEW},
    )


def downgrade() -> None:
    """Give each stored key its old name."""
    bind = op.get_bind()
    back = [(new, old) for new, old in _BACKWARD.items()]
    bind.execute(
        sa.text("DELETE FROM team_role_permission WHERE permission IN :keys").bindparams(
            sa.bindparam("keys", expanding=True)
        ),
        {"keys": list(_STAFF)},
    )
    bind.execute(
        sa.text(
            "INSERT INTO team_role_permission (role_id, permission) "
            "SELECT role_id, :extra FROM team_role_permission WHERE permission = :new "
            "ON CONFLICT DO NOTHING"
        ),
        {"extra": _AUDIT_EXTRA, "new": _AUDIT_NEW},
    )
    _rename_refs(_BACKWARD)
    _rename_overrides(back)
    _rename_role_keys(back)
