"""The schema and the stored names say team, not Gremium (spec 003702, 003703, 003514).

Revision ID: 1c4971716c7c
Revises: 89ccf09d67b8
Create Date: 2026-12-16

The upgrade:

* renames the thirteen columns that held a Gremium id, with their foreign keys and their
  indexes, and builds the view ``mv_status_distribution`` with the column ``team_id``;
* changes the link kind ``gremium`` to ``team``: the checks of ``link``, the rows, and
  the trigger ``link_drop_ends`` of the table ``team``;
* drops the column ``team.slug`` (spec 003514);
* drops the permissions ``team.create``, ``team.manage`` and ``todo.create_board``
  (spec 003565, 003583); a role that held ``team.manage`` gets ``team.roles`` and
  ``info.write``;
* gives each stored name with Gremium or committee its new name (spec 003703): the
  flows, the forms, their snapshots, the mail templates, the links, the document
  types, the webhooks, the outside decisions, the plan steps, the budget skips, the
  cancel reasons of the votes, the placeholders of the UI text overrides and the
  OAuth scope ``committees:write``. A name is renamed by its position in the JSON: a
  key of an object, or a value under a key that holds a name of the platform (``type``,
  ``kind``). The data that an admin wrote stays as it is, also when it holds one of the
  words: the key of a form field, an option value, the field and the value of a guard,
  the key of a role. The form fields and the answers keep these names, so a rename
  would cut the guards and the actions from them;
* puts the two ends of each link with the new kind into the stored order.

The audit log keeps each entry as it is: it is a hash chain (spec 000183). The keys of
``ui_translation`` follow in a later migration, after the frontend catalogue has its
new keys.

The downgrade gives the old names back, at the same positions. The slug of a team comes
back from its id, and a removed permission does not come back.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "1c4971716c7c"
down_revision: str | Sequence[str] | None = "89ccf09d67b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: (table, old column, new column, has a foreign key to team, has an index).
COLUMNS: tuple[tuple[str, str, str, bool, bool], ...] = (
    ("application", "gremium_id", "team_id", True, True),
    ("application", "vote_gremium_id", "vote_team_id", True, True),
    ("application_decision", "basis_gremium_id", "basis_team_id", False, False),
    ("application_type", "gremium_id", "team_id", True, False),
    ("budget", "gremium_id", "team_id", True, True),
    ("budget", "view_gremium_id", "view_team_id", True, True),
    ("budget", "decision_gremium_id", "decision_team_id", True, True),
    ("budget_plan_step", "gremium_id", "team_id", True, False),
    ("meeting", "gremium_id", "team_id", True, True),
    ("meeting_delegation", "gremium_id", "team_id", True, False),
    ("protocol", "gremium_id", "team_id", True, True),
    ("webhook", "gremium_ids", "team_ids", False, False),
)

_OLD_KIND = "gremium"
_NEW_KIND = "team"

#: The permissions that go (spec 003565, 003583, 003586).
_DROPPED_PERMISSIONS = ("team.create", "team.manage", "todo.create_board")
#: What a role that held ``team.manage`` gets instead (owner decision 2026-12-16).
_MANAGE_HEIRS = ("team.roles", "info.write")

_OLD_SCOPE = "committees:write"
_NEW_SCOPE = "teams:write"

#: The stored names of a word, longest first, and their new names.
_WORDS: tuple[tuple[str, str], ...] = (
    ("gremiums", "teams"),
    ("gremium", "team"),
    ("gremien", "teams"),
    ("committees", "teams"),
    ("committee", "team"),
)
#: Each word in its three spellings, case-sensitive, so that ``gremiumSource`` matches
#: ``gremium`` and not ``gremiums``.
_NEW_OF: dict[str, str] = {
    spelled_old: spelled_new
    for old, new in _WORDS
    for spelled_old, spelled_new in (
        (old, new),
        (old.capitalize(), new.capitalize()),
        (old.upper(), new.upper()),
    )
}
_WORD = re.compile("|".join(_NEW_OF))
#: A stored name: a key or a value that looks like an identifier, never a text.
_NAME = re.compile(r"[a-z][A-Za-z0-9_]*")

#: The stored names of the table of spec 003703 and of the same pattern, back to the
#: old ones. The downgrade replaces only these, because a new name such as ``teamId``
#: can also be a name that had no old form.
_BACK: Mapping[str, str] = {
    "teamId": "gremiumId",
    "teamIds": "gremiumIds",
    "teamSource": "gremiumSource",
    "isInTeam": "isInCommittee",
    "isInVoteTeam": "isInVoteGremium",
    "applicantTeamIs": "applicantCommitteeIs",
    "budgetHasDecisionTeam": "budgetHasDecisionGremium",
    "assignBudgetFromApplicantTeam": "assignBudgetFromApplicantGremium",
    "voteTeam": "voteGremium",
    "budgetTeam": "budgetGremium",
    "voteTeamId": "voteGremiumId",
    "viewTeamId": "viewGremiumId",
    "decisionTeamId": "decisionGremiumId",
    "team_select": "gremium_select",
    "team_message": "gremium_message",
    "teamName": "gremiumName",
    "team": "gremium",
}


def _new_name(name: str) -> str:
    """Return the new name of a stored name: each old word becomes its new word."""
    return _WORD.sub(lambda match: _NEW_OF[match.group(0)], name)


def _forward(value: str) -> str:
    """Rename a stored name; leave a text alone."""
    return _new_name(value) if _NAME.fullmatch(value) and _WORD.search(value) else value


def _backward(value: str) -> str:
    """Give a stored name of the table its old name back."""
    return _BACK.get(value, value)


#: The keys whose value is a stored name of the platform: the type of a form field or
#: of an action, the kind of a recipient or of a link end, the kinds of a document row,
#: the fact of a protocol row, the source of the team of a vote state, the key of a mail
#: template and the chosen fields of a webhook. Only a string under one of these keys is
#: renamed, directly or as an item of its list.
_NAME_VALUE_KEYS = frozenset(
    {"type", "kind", "kinds", "fact", "fields", "gremiumSource", "teamSource", "templateKey"}
)
#: The keys whose whole value is data that an admin wrote: the value-to-cost-centre map
#: of ``assignBudgetFromMap``, the options of a form field, the operands of ``compare``,
#: the JsonLogic of a form field and the editor layout, whose keys are the keys of the
#: states. Nothing below such a key is renamed, because the form fields, the answers,
#: the option values and the states that they name keep their keys.
_DATA_KEYS = frozenset({"map", "options", "compare", "visibleIf", "compute", "default", "layout"})


def _walk(value: Any, rename: Callable[[str], str], under: str | None = None) -> Any:
    """Rename the stored names of a JSON value by their position.

    A key of an object is a name of the platform, except below a key of ``_DATA_KEYS``.
    A string is a name of the platform only under a key of ``_NAME_VALUE_KEYS``
    (``under``). Each other string is data of an admin and stays: the field of a guard
    or of ``assignBudgetFromField``, the value of a comparison, the key of a role, the
    key and the option values of a form field. A rename of these by their look would
    cut them from the form fields and the answers, which keep their names.
    """
    if isinstance(value, dict):
        return {
            rename(k): (v if k in _DATA_KEYS else _walk(v, rename, k)) for k, v in value.items()
        }
    if isinstance(value, list):
        return [_walk(v, rename, under) for v in value]
    if isinstance(value, str) and under in _NAME_VALUE_KEYS:
        return rename(value)
    return value


#: The JSON columns that hold stored names: (table, key column, JSON column, filter).
#: ``form_field.options`` is not among them: it holds only the option values and labels
#: that an admin wrote.
_JSON_COLUMNS: tuple[tuple[str, str, str, str], ...] = (
    ("state", "id", "config", ""),
    ("transition", "id", "guard", ""),
    ("transition", "id", "actions", ""),
    ("config_revision", "id", "snapshot", "entity_type IN ('flow', 'form', 'document_type')"),
    ("form_field", "id", "validation", ""),
    ("mail_template", "id", "placeholders", ""),
    ("document_type", "id", "content", ""),
    ("webhook", "id", "subscriptions", ""),
    ("status_event", "id", "outside_decision", ""),
    ("budget_plan_version", "id", "steps", ""),
)
#: The text columns whose whole value is a stored name: (table, key column, column).
_TEXT_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("form_field", "id", "type"),
    ("mail_template", "id", "key"),
    ("application_budget_skip", "id", "action"),
    ("application_budget_skip", "id", "reason"),
    ("vote", "id", "cancel_reason"),
)
#: The Jinja names of the mail templates, inside ``{{ }}`` and ``{% %}`` only.
_JINJA = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})", re.DOTALL)
_JINJA_NAMES: tuple[tuple[str, str], ...] = (("gremiumName", "teamName"), ("gremium", "team"))
_MAIL_TEXT_COLUMNS = ("subject_i18n", "body_i18n", "body_html_i18n")
#: The placeholders of a UI text override by the same pattern (spec 003703).
_UI_PLACEHOLDERS: tuple[tuple[str, str], ...] = (("{gremium}", "{team}"), ("{committee}", "{team}"))


#: The update guard of an append-only table whose stored names change (spec 003703).
_APPEND_ONLY = {"config_revision": "trg_config_revision_no_update"}


def _has_column(bind: sa.Connection, table: str, column: str) -> bool:
    return column in {c["name"] for c in sa.inspect(bind).get_columns(table)}


def _key_of(bind: sa.Connection, table: str, key: str) -> str:
    """Return the key column of a table: ``key`` when it exists, else the first column."""
    if _has_column(bind, table, key):
        return key
    return sa.inspect(bind).get_columns(table)[0]["name"]


def _rename_json(rename: Callable[[str], str]) -> None:
    """Rename the stored names of each JSON column; the column name is the first key."""
    bind = op.get_bind()
    for table, key, column, where in _JSON_COLUMNS:
        if not _has_column(bind, table, column):
            continue
        pk = _key_of(bind, table, key)
        clause = f" AND {where}" if where else ""
        rows = bind.execute(
            sa.text(f"SELECT {pk}, {column} FROM {table} WHERE {column} IS NOT NULL{clause}")
        ).all()
        changed = [(k, _walk(v, rename, column)) for k, v in rows]
        changed = [(k, new) for (k, new), (_, old) in zip(changed, rows, strict=True) if new != old]
        if not changed:
            continue
        guard = _APPEND_ONLY.get(table)
        if guard:
            op.execute(f"ALTER TABLE {table} DISABLE TRIGGER {guard}")
        for row_key, new in changed:
            bind.execute(
                sa.text(f"UPDATE {table} SET {column} = CAST(:v AS jsonb) WHERE {pk} = :k"),
                {"v": json.dumps(new), "k": row_key},
            )
        if guard:
            op.execute(f"ALTER TABLE {table} ENABLE TRIGGER {guard}")


def _rename_text(rename: Callable[[str], str]) -> None:
    bind = op.get_bind()
    for table, key, column in _TEXT_COLUMNS:
        if not _has_column(bind, table, column):
            continue
        pk = _key_of(bind, table, key)
        rows = bind.execute(
            sa.text(f"SELECT {pk}, {column} FROM {table} WHERE {column} IS NOT NULL")
        ).all()
        for row_key, value in rows:
            new = rename(value)
            if new != value:
                bind.execute(
                    sa.text(f"UPDATE {table} SET {column} = :v WHERE {pk} = :k"),
                    {"v": new, "k": row_key},
                )


def _jinja(text: str, pairs: Sequence[tuple[str, str]]) -> str:
    def block(match: re.Match[str]) -> str:
        out = match.group(0)
        for old, new in pairs:
            out = re.sub(rf"\b{old}\b", new, out)
        return out

    return _JINJA.sub(block, text)


def _rename_mail_texts(pairs: Sequence[tuple[str, str]]) -> None:
    bind = op.get_bind()
    for column in _MAIL_TEXT_COLUMNS:
        if not _has_column(bind, "mail_template", column):
            continue
        rows = bind.execute(
            sa.text(f"SELECT id, {column} FROM mail_template WHERE {column} IS NOT NULL")
        ).all()
        for row_key, value in rows:
            new = {k: _jinja(v, pairs) if isinstance(v, str) else v for k, v in value.items()}
            if new != value:
                bind.execute(
                    sa.text(f"UPDATE mail_template SET {column} = CAST(:v AS jsonb) WHERE id = :k"),
                    {"v": json.dumps(new), "k": row_key},
                )


def _rename_ui_placeholders(pairs: Sequence[tuple[str, str]]) -> None:
    for old, new in pairs:
        op.execute(
            sa.text(
                "UPDATE ui_translation SET value = replace(value, :o, :n) WHERE value LIKE :p"
            ).bindparams(o=old, n=new, p=f"%{old}%")
        )


def _rename_scopes(old: str, new: str) -> None:
    for table in ("oauth_token", "oauth_authorization_code"):
        op.execute(
            sa.text(
                f"UPDATE {table} SET scope = btrim(regexp_replace(' ' || scope || ' ', "
                "' ' || :o || ' ', ' ' || :n || ' ', 'g')) WHERE ' ' || scope || ' ' LIKE :p"
            ).bindparams(o=old, n=new, p=f"% {old} %")
        )


def _rename_columns(pairs: Sequence[tuple[str, str, str, bool, bool]], *, back: bool) -> None:
    for table, old, new, has_fk, has_index in pairs:
        src, dst = (new, old) if back else (old, new)
        op.execute(f"ALTER TABLE {table} RENAME COLUMN {src} TO {dst}")
        if has_fk:
            op.execute(
                f"ALTER TABLE {table} RENAME CONSTRAINT fk_{table}_{src}_team "
                f"TO fk_{table}_{dst}_team"
            )
        if has_index:
            op.execute(f"ALTER INDEX IF EXISTS ix_{table}_{src} RENAME TO ix_{table}_{dst}")


def _status_view(column: str) -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_status_distribution")
    op.execute(
        f"""
        CREATE MATERIALIZED VIEW mv_status_distribution AS
        SELECT a.{column}           AS {column},
               a.current_state_id AS current_state_id,
               COUNT(*)           AS application_count
        FROM application a
        GROUP BY a.{column}, a.current_state_id
        WITH DATA
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_mv_status_distribution "
        f"ON mv_status_distribution ({column}, current_state_id) NULLS NOT DISTINCT"
    )


def _link_kinds(old: str, new: str) -> None:
    bind = op.get_bind()
    kinds: list[str] = []
    for side in ("a", "b"):
        definition = bind.execute(
            sa.text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conname = :n AND conrelid = 'link'::regclass"
            ),
            {"n": f"ck_link_{side}_kind"},
        ).scalar_one()
        kinds = re.findall(r"'([a-z_]+)'::text", definition)
        op.execute(f"ALTER TABLE link DROP CONSTRAINT ck_link_{side}_kind")
    op.execute(sa.text("UPDATE link SET a_kind = :n WHERE a_kind = :o").bindparams(o=old, n=new))
    op.execute(sa.text("UPDATE link SET b_kind = :n WHERE b_kind = :o").bindparams(o=old, n=new))
    _order_links()
    listed = ", ".join(f"'{new if k == old else k}'" for k in kinds)
    for side in ("a", "b"):
        op.execute(
            f"ALTER TABLE link ADD CONSTRAINT ck_link_{side}_kind CHECK ({side}_kind IN ({listed}))"
        )
    op.execute("DROP TRIGGER IF EXISTS link_drop_ends ON team")
    op.execute(
        "CREATE TRIGGER link_drop_ends AFTER DELETE ON team "
        f"FOR EACH ROW EXECUTE FUNCTION link_drop_ends('{new}')"
    )


def _order_links() -> None:
    """Put the two ends of each link into the stored order again.

    ``link`` keeps its ends in the byte order of the kind, then of the id, and each
    lookup of a link builds the pair in that order. The new name of a kind sorts at a
    different place, so a renamed row can stand the wrong way round: the lookup then
    misses it and the same link can be made a second time. A row whose turned twin
    exists goes, because the unique index allows one row per pair.
    """
    wrong = '(l.a_kind COLLATE "C", l.a_id) > (l.b_kind COLLATE "C", l.b_id)'
    op.execute(
        f"DELETE FROM link l USING link o WHERE {wrong} AND o.a_kind = l.b_kind "
        "AND o.a_id = l.b_id AND o.b_kind = l.a_kind AND o.b_id = l.a_id"
    )
    op.execute(
        "UPDATE link l SET a_kind = l.b_kind, a_id = l.b_id, b_kind = l.a_kind, b_id = l.a_id "
        f"WHERE {wrong}"
    )


def _permissions() -> None:
    op.execute(
        sa.text(
            "INSERT INTO team_role_permission (role_id, permission) "
            "SELECT DISTINCT p.role_id, h.permission FROM team_role_permission p "
            "CROSS JOIN unnest(CAST(:heirs AS text[])) AS h(permission) "
            "WHERE p.permission = 'team.manage' ON CONFLICT DO NOTHING"
        ).bindparams(heirs=list(_MANAGE_HEIRS))
    )
    op.execute(
        sa.text("DELETE FROM team_role_permission WHERE permission = ANY(:p)").bindparams(
            p=list(_DROPPED_PERMISSIONS)
        )
    )


def upgrade() -> None:
    """Rename the schema objects and the stored names; drop the slug and three keys."""
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_status_distribution")
    _rename_columns(COLUMNS, back=False)
    _status_view("team_id")
    _link_kinds(_OLD_KIND, _NEW_KIND)
    op.execute("ALTER TABLE team DROP COLUMN slug")
    _permissions()
    _rename_json(_forward)
    _rename_text(_forward)
    _rename_mail_texts(_JINJA_NAMES)
    _rename_ui_placeholders(_UI_PLACEHOLDERS)
    _rename_scopes(_OLD_SCOPE, _NEW_SCOPE)


def downgrade() -> None:
    """Give the old names back; the slug of a team comes back from its id."""
    _rename_scopes(_NEW_SCOPE, _OLD_SCOPE)
    _rename_mail_texts([(new, old) for old, new in _JINJA_NAMES])
    _rename_text(_backward)
    _rename_json(_backward)
    op.execute("ALTER TABLE team ADD COLUMN slug TEXT")
    op.execute("UPDATE team SET slug = 'team-' || replace(id::text, '-', '')")
    op.execute("ALTER TABLE team ADD CONSTRAINT uq_team_slug UNIQUE (slug)")
    _link_kinds(_NEW_KIND, _OLD_KIND)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_status_distribution")
    _rename_columns(COLUMNS, back=True)
    _status_view("gremium_id")
