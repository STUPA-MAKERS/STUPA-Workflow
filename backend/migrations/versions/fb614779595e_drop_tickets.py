"""Remove the tickets (spec 003283) and make the board "Plattform" a team board (spec 003282).

The upgrade

1. makes each board of the kind ``permission`` the board of a new team without a
   Gremium, with the name of the board. Each active holder of the permission of the
   board (a role assignment or an OIDC group mapped to a role that holds it, and the
   admin role) becomes a ``manager`` of the team. Then it drops ``todo_board.permission``
   and the kind ``permission`` from the checks,
2. deletes the attachments of the tickets and of their notes, the links with a ticket
   end and the Paperless filings of the kind ``ticket_file``, and drops the ticket
   columns of ``attachment`` and the kinds from the checks,
3. removes the ticket events from the subscriptions of the webhooks, the ticket mail
   templates and the mail and push switches of the ticket kinds,
4. removes ``ticket.manage``, ``ticket.work`` and ``admin.ticket_mail`` from the roles
   and the Gremium roles,
5. removes the keys ``tickets`` and ``features.tickets`` from every site configuration,
6. drops the eight ticket tables,
7. removes the objects of the deleted files (attachments and stored mail sources) from
   the attachment bucket. A migration that cannot reach the object storage logs a
   warning and leaves the objects; the rows are gone in any case.

Idempotent: a fresh database gets ``todo_board`` and ``attachment`` from the
``create_all`` baseline (0001) without the ticket columns.

The downgrade brings back the empty tables, the columns and the checks. It does not
bring back the data, the permissions or the boards of the kind ``permission``: the
team keeps the board.

Revision ID: fb614779595e
Revises: 42c869a02abe
Create Date: 2026-12-02 23:30:00.000000
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fb614779595e"
down_revision: str | None = "42c869a02abe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger("alembic.runtime.migration")

_TABLES: tuple[str, ...] = (
    "ticket_mail",
    "ticket_sender_block",
    "ticket_event",
    "ticket_note",
    "ticket",
    "ticket_mailbox",
    "ticket_category",
    "ticket_area",
)
_PERMISSIONS: tuple[str, ...] = ("ticket.manage", "ticket.work", "admin.ticket_mail")
_TEMPLATES: tuple[str, ...] = (
    "ticket_created",
    "ticket_received",
    "ticket_assigned",
    "ticket_answer",
    "ticket_message",
    "ticket_mentioned",
)
_KINDS: tuple[str, ...] = ("ticket_created", "ticket_message", "ticket_answer", "ticket_assigned")

_LINK_KINDS: tuple[str, ...] = (
    "application",
    "meeting",
    "agenda_item",
    "vote",
    "appointment",
    "gremium",
    "invoice",
    "expense",
    "order",
    "event",
    "budget",
    "todo",
    "paperless",
)
_LINK_KINDS_OLD: tuple[str, ...] = (*_LINK_KINDS[:-2], "ticket", *_LINK_KINDS[-2:])
_FILING_KINDS: tuple[str, ...] = (
    "protocol",
    "protocol_public",
    "application",
    "attachment",
    "plan",
)

_BOARD_OWNER = (
    "(kind = 'team' AND team_id IS NOT NULL AND owner_id IS NULL) OR "
    "(kind = 'personal' AND owner_id IS NOT NULL AND team_id IS NULL) OR "
    "(kind = 'free' AND team_id IS NULL AND owner_id IS NULL)"
)
_BOARD_OWNER_OLD = (
    "(kind = 'team' AND team_id IS NOT NULL AND owner_id IS NULL AND permission IS NULL) OR "
    "(kind = 'personal' AND owner_id IS NOT NULL AND team_id IS NULL AND permission IS NULL) OR "
    "(kind = 'permission' AND permission IS NOT NULL AND team_id IS NULL "
    "AND owner_id IS NULL) OR "
    "(kind = 'free' AND team_id IS NULL AND owner_id IS NULL AND permission IS NULL)"
)
_ATTACHMENT_OWNER = (
    "num_nonnulls(application_id, todo_comment_id, comment_id, order_id, draft_token_hash) = 1"
)
_ATTACHMENT_OWNER_OLD = (
    "num_nonnulls(application_id, ticket_id, ticket_note_id, todo_comment_id, comment_id, "
    "order_id, draft_token_hash) = 1"
)

#: The holders of the permission ``:perm``, as ``app.modules.auth.people.permission_holders``.
_HOLDERS = """
WITH roles AS (
    SELECT role_id AS id FROM role_permission WHERE permission = :perm
    UNION SELECT id FROM role WHERE key = 'admin'
)
SELECT p.id FROM principal p
WHERE p.active AND p.merged_into IS NULL AND (
    p.id IN (SELECT principal_id FROM role_assignment WHERE role_id IN (SELECT id FROM roles))
    OR EXISTS (
        SELECT 1 FROM group_mapping g
        WHERE g.role_id IN (SELECT id FROM roles)
          AND COALESCE(p.oidc_groups, '[]'::jsonb) ? g.oidc_group
    )
)
"""

_UPGRADE: tuple[str, ...] = (
    "DELETE FROM link WHERE a_kind = 'ticket' OR b_kind = 'ticket'",
    "DELETE FROM paperless_filing WHERE kind = 'ticket_file'",
    "UPDATE webhook SET subscriptions = COALESCE(("
    "SELECT jsonb_agg(s) FROM jsonb_array_elements(subscriptions) s "
    "WHERE s ->> 'event' NOT LIKE 'ticket.%'), '[]'::jsonb) "
    "WHERE EXISTS (SELECT 1 FROM jsonb_array_elements(subscriptions) s "
    "WHERE s ->> 'event' LIKE 'ticket.%')",
    "DELETE FROM mail_template WHERE key IN ({templates})",
    "DELETE FROM notification_preference WHERE kind IN ({kinds})",
    "DELETE FROM push_preference WHERE kind IN ({kinds})",
    "DELETE FROM role_permission WHERE permission IN ({permissions})",
    "UPDATE gremium_role SET permissions = permissions - ARRAY[{permissions}] "
    "WHERE permissions ?| ARRAY[{permissions}]",
    "UPDATE site_config_version SET branding = (branding - 'tickets') #- '{{features,tickets}}' "
    "WHERE branding ? 'tickets' OR COALESCE(branding -> 'features', '{{}}'::jsonb) ? 'tickets'",
)


def _listed(values: Sequence[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _has_column(table: str, column: str) -> bool:
    return column in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _checks(table: str, name: str, condition: str) -> tuple[str, ...]:
    return (
        f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS ck_{table}_{name}",
        f"ALTER TABLE {table} ADD CONSTRAINT ck_{table}_{name} CHECK ({condition})",
    )


def _link_checks(kinds: Sequence[str]) -> tuple[str, ...]:
    return tuple(
        stmt
        for side in ("a", "b")
        for stmt in _checks("link", f"{side}_kind", f"{side}_kind IN ({_listed(kinds)})")
    )


def _boards_to_teams(bind: sa.Connection) -> None:
    """Make each board of the kind ``permission`` the board of a new team (spec 003282)."""
    boards = bind.execute(
        sa.text("SELECT id, name, permission FROM todo_board WHERE kind = 'permission'")
    ).all()
    for board_id, name, permission in boards:
        team_id = uuid.uuid4()
        bind.execute(
            sa.text("INSERT INTO team (id, name) VALUES (:id, :name)"),
            {"id": team_id, "name": name},
        )
        bind.execute(
            sa.text(
                "INSERT INTO team_member (team_id, principal_id, role) "
                f"SELECT :team, h.id, 'manager' FROM ({_HOLDERS}) h "
                "ON CONFLICT DO NOTHING"
            ),
            {"team": team_id, "perm": permission},
        )
        bind.execute(
            sa.text(
                "UPDATE todo_board SET kind = 'team', team_id = :team, permission = NULL "
                "WHERE id = :board"
            ),
            {"team": team_id, "board": board_id},
        )


def _ticket_files(bind: sa.Connection) -> list[str]:
    """Delete the attachments of the tickets and return the keys of all ticket objects."""
    keys: list[str] = []
    if _has_column("attachment", "ticket_id"):
        keys += bind.execute(
            sa.text(
                "DELETE FROM attachment WHERE ticket_id IS NOT NULL OR ticket_note_id IS NOT NULL "
                "RETURNING storage_key"
            )
        ).scalars()
    if _has_table("ticket_mail"):
        keys += bind.execute(
            sa.text("SELECT source_key FROM ticket_mail WHERE source_key IS NOT NULL")
        ).scalars()
    return [key for key in keys if key]


def _remove_objects(keys: Sequence[str]) -> None:
    """Remove the objects of the deleted ticket files, best effort."""
    if not keys:
        return
    try:
        from minio import Minio

        from app.settings import get_settings

        settings = get_settings()
        if not settings.storage_enabled or settings.minio_endpoint is None:
            logger.warning("tickets: no object storage, %d ticket objects stay", len(keys))
            return
        client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        for key in keys:
            client.remove_object(settings.minio_bucket, key)
    except Exception as exc:  # the rows are gone, the objects are best effort
        logger.warning("tickets: could not remove the ticket objects (%s)", type(exc).__name__)


def upgrade() -> None:
    """Upgrade the schema to this revision."""
    bind = op.get_bind()
    if _has_column("todo_board", "permission"):
        _boards_to_teams(bind)
    keys = _ticket_files(bind)
    for stmt in _UPGRADE:
        op.execute(
            stmt.format(
                templates=_listed(_TEMPLATES),
                kinds=_listed(_KINDS),
                permissions=_listed(_PERMISSIONS),
            )
        )
    for stmt in (
        *_link_checks(_LINK_KINDS),
        *_checks("paperless_filing", "kind", f"kind IN ({_listed(_FILING_KINDS)})"),
        "ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_owner",
        "ALTER TABLE todo_board DROP COLUMN IF EXISTS permission",
        *_checks("todo_board", "kind", "kind IN ('team', 'personal', 'free')"),
        *_checks("todo_board", "owner", _BOARD_OWNER),
        "ALTER TABLE attachment DROP CONSTRAINT IF EXISTS ck_attachment_draft_xor_application",
        "ALTER TABLE attachment DROP COLUMN IF EXISTS ticket_id",
        "ALTER TABLE attachment DROP COLUMN IF EXISTS ticket_note_id",
        *_checks("attachment", "draft_xor_application", _ATTACHMENT_OWNER),
        *(f"DROP TABLE IF EXISTS {table} CASCADE" for table in _TABLES),
    ):
        op.execute(stmt)
    _remove_objects(keys)


#: The ticket tables as the revision before this one left them (empty).
_RESTORE: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS ticket_area (
        name text NOT NULL,
        gremium_id uuid,
        platform boolean DEFAULT false NOT NULL,
        notify_new boolean DEFAULT true NOT NULL,
        in_app boolean DEFAULT false NOT NULL,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        updated_at timestamp with time zone DEFAULT now() NOT NULL,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        CONSTRAINT pk_ticket_area PRIMARY KEY (id),
        CONSTRAINT uq_ticket_area_name UNIQUE (name),
        CONSTRAINT ck_ticket_area_platform_without_gremium
            CHECK ((NOT platform) OR (gremium_id IS NULL)),
        CONSTRAINT fk_ticket_area_gremium_id_gremium FOREIGN KEY (gremium_id)
            REFERENCES gremium (id) ON DELETE SET NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_area_gremium_id ON ticket_area (gremium_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_ticket_area_one_platform "
    "ON ticket_area (platform) WHERE platform",
    "INSERT INTO ticket_area (id, name, platform) "
    "SELECT '7a11e700-0000-4000-8000-000000000001', 'Plattform', true "
    "WHERE NOT EXISTS (SELECT 1 FROM ticket_area WHERE platform)",
    """
    CREATE TABLE IF NOT EXISTS ticket_category (
        area_id uuid NOT NULL,
        name text NOT NULL,
        position integer DEFAULT 0 NOT NULL,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_ticket_category PRIMARY KEY (id),
        CONSTRAINT uq_ticket_category_area_name UNIQUE (area_id, name)
            DEFERRABLE INITIALLY DEFERRED,
        CONSTRAINT fk_ticket_category_area_id_ticket_area FOREIGN KEY (area_id)
            REFERENCES ticket_area (id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_category_area_id ON ticket_category (area_id)",
    """
    CREATE TABLE IF NOT EXISTS ticket_mailbox (
        area_id uuid NOT NULL,
        address citext NOT NULL,
        imap_host text NOT NULL,
        imap_port integer NOT NULL,
        imap_user text NOT NULL,
        imap_password text NOT NULL,
        smtp_host text NOT NULL,
        smtp_port integer NOT NULL,
        smtp_user text NOT NULL,
        smtp_password text NOT NULL,
        done_folder text NOT NULL,
        enabled boolean DEFAULT false NOT NULL,
        uid_validity bigint,
        last_uid bigint DEFAULT 0 NOT NULL,
        failures integer DEFAULT 0 NOT NULL,
        last_error text,
        fetched_at timestamp with time zone,
        signature text DEFAULT '' NOT NULL,
        confirm boolean DEFAULT false NOT NULL,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        updated_at timestamp with time zone DEFAULT now() NOT NULL,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        CONSTRAINT pk_ticket_mailbox PRIMARY KEY (id),
        CONSTRAINT uq_ticket_mailbox_area_id UNIQUE (area_id),
        CONSTRAINT fk_ticket_mailbox_area_id_ticket_area FOREIGN KEY (area_id)
            REFERENCES ticket_area (id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ticket (
        number text NOT NULL,
        area_id uuid NOT NULL,
        category_id uuid,
        kind text,
        title text NOT NULL,
        body text NOT NULL,
        status text DEFAULT 'new' NOT NULL,
        reporter_principal_id uuid,
        reporter_email citext,
        reporter_name text,
        assignee_id uuid,
        duplicate_of_id uuid,
        follow_up_of_id uuid,
        source text DEFAULT 'help' NOT NULL,
        context jsonb DEFAULT '{}'::jsonb NOT NULL,
        closed_at timestamp with time zone,
        anonymized_at timestamp with time zone,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        updated_at timestamp with time zone DEFAULT now() NOT NULL,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        CONSTRAINT pk_ticket PRIMARY KEY (id),
        CONSTRAINT uq_ticket_number UNIQUE (number),
        CONSTRAINT ck_ticket_kind CHECK (kind IN ('bug', 'question', 'idea', 'barrier')),
        CONSTRAINT ck_ticket_reporter CHECK (
            anonymized_at IS NOT NULL OR num_nonnulls(reporter_principal_id, reporter_email) = 1
        ),
        CONSTRAINT ck_ticket_source CHECK (source IN ('help', 'mail', 'team')),
        CONSTRAINT ck_ticket_status
            CHECK (status IN ('new', 'in_progress', 'done', 'rejected', 'waiting')),
        CONSTRAINT fk_ticket_area_id_ticket_area FOREIGN KEY (area_id) REFERENCES ticket_area (id),
        CONSTRAINT fk_ticket_category_id_ticket_category FOREIGN KEY (category_id)
            REFERENCES ticket_category (id) ON DELETE SET NULL,
        CONSTRAINT fk_ticket_reporter_principal_id_principal FOREIGN KEY (reporter_principal_id)
            REFERENCES principal (id),
        CONSTRAINT fk_ticket_assignee_id_principal FOREIGN KEY (assignee_id)
            REFERENCES principal (id),
        CONSTRAINT fk_ticket_duplicate_of_id_ticket FOREIGN KEY (duplicate_of_id)
            REFERENCES ticket (id) ON DELETE SET NULL,
        CONSTRAINT fk_ticket_follow_up_of_id_ticket FOREIGN KEY (follow_up_of_id)
            REFERENCES ticket (id) ON DELETE SET NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_area_id ON ticket (area_id)",
    "CREATE INDEX IF NOT EXISTS ix_ticket_assignee ON ticket (assignee_id)",
    "CREATE INDEX IF NOT EXISTS ix_ticket_created_at ON ticket (created_at)",
    "CREATE INDEX IF NOT EXISTS ix_ticket_status ON ticket (status)",
    "DROP TRIGGER IF EXISTS link_drop_ends ON ticket",
    "CREATE TRIGGER link_drop_ends AFTER DELETE ON ticket "
    "FOR EACH ROW EXECUTE FUNCTION link_drop_ends('ticket')",
    """
    CREATE TABLE IF NOT EXISTS ticket_note (
        ticket_id uuid NOT NULL,
        author_id uuid,
        body text NOT NULL,
        visibility text DEFAULT 'internal' NOT NULL,
        mentions jsonb DEFAULT '[]'::jsonb NOT NULL,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        edited_at timestamp with time zone,
        deleted_at timestamp with time zone,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_ticket_note PRIMARY KEY (id),
        CONSTRAINT ck_ticket_note_visibility CHECK (visibility IN ('internal', 'public')),
        CONSTRAINT fk_ticket_note_ticket_id_ticket FOREIGN KEY (ticket_id)
            REFERENCES ticket (id) ON DELETE CASCADE,
        CONSTRAINT fk_ticket_note_author_id_principal FOREIGN KEY (author_id)
            REFERENCES principal (id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_note_ticket_id ON ticket_note (ticket_id)",
    """
    CREATE TABLE IF NOT EXISTS ticket_event (
        ticket_id uuid NOT NULL,
        actor_id uuid,
        kind text NOT NULL,
        payload jsonb DEFAULT '{}'::jsonb NOT NULL,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_ticket_event PRIMARY KEY (id),
        CONSTRAINT ck_ticket_event_kind CHECK (kind IN (
            'created', 'status', 'assignee', 'kind', 'todo_done', 'category', 'area', 'mail_auto'
        )),
        CONSTRAINT fk_ticket_event_ticket_id_ticket FOREIGN KEY (ticket_id)
            REFERENCES ticket (id) ON DELETE CASCADE,
        CONSTRAINT fk_ticket_event_actor_id_principal FOREIGN KEY (actor_id)
            REFERENCES principal (id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_event_ticket_id ON ticket_event (ticket_id)",
    """
    CREATE TABLE IF NOT EXISTS ticket_mail (
        mailbox_id uuid,
        ticket_id uuid NOT NULL,
        note_id uuid,
        direction text DEFAULT 'in' NOT NULL,
        message_id text NOT NULL,
        from_address citext,
        from_name text,
        cc jsonb DEFAULT '[]'::jsonb NOT NULL,
        subject text,
        source_key text,
        source_size bigint DEFAULT 0 NOT NULL,
        source_scan text,
        skipped jsonb DEFAULT '[]'::jsonb NOT NULL,
        automatic boolean DEFAULT false NOT NULL,
        sender_checked boolean DEFAULT false NOT NULL,
        to_addresses jsonb DEFAULT '[]'::jsonb NOT NULL,
        state text,
        attempts integer DEFAULT 0 NOT NULL,
        send_error text,
        next_try_at timestamp with time zone,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_ticket_mail PRIMARY KEY (id),
        CONSTRAINT uq_ticket_mail_mailbox_message UNIQUE (mailbox_id, message_id),
        CONSTRAINT ck_ticket_mail_direction CHECK (direction IN ('in', 'out')),
        CONSTRAINT ck_ticket_mail_state
            CHECK (state IS NULL OR state IN ('sending', 'sent', 'failed')),
        CONSTRAINT fk_ticket_mail_mailbox_id_ticket_mailbox FOREIGN KEY (mailbox_id)
            REFERENCES ticket_mailbox (id) ON DELETE SET NULL,
        CONSTRAINT fk_ticket_mail_ticket_id_ticket FOREIGN KEY (ticket_id)
            REFERENCES ticket (id) ON DELETE CASCADE,
        CONSTRAINT fk_ticket_mail_note_id_ticket_note FOREIGN KEY (note_id)
            REFERENCES ticket_note (id) ON DELETE SET NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ticket_mail_message_id ON ticket_mail (message_id)",
    "CREATE INDEX IF NOT EXISTS ix_ticket_mail_sending ON ticket_mail (next_try_at) "
    "WHERE state = 'sending'",
    "CREATE INDEX IF NOT EXISTS ix_ticket_mail_ticket_id ON ticket_mail (ticket_id)",
    """
    CREATE TABLE IF NOT EXISTS ticket_sender_block (
        principal_id uuid,
        email text,
        source_ticket_id uuid,
        created_by uuid,
        created_at timestamp with time zone DEFAULT now() NOT NULL,
        hit_count integer DEFAULT 0 NOT NULL,
        last_hit_at timestamp with time zone,
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_ticket_sender_block PRIMARY KEY (id),
        CONSTRAINT ck_ticket_sender_block_email_lower CHECK (email IS NULL OR email = lower(email)),
        CONSTRAINT ck_ticket_sender_block_target CHECK (num_nonnulls(principal_id, email) = 1),
        CONSTRAINT fk_ticket_sender_block_principal_id_principal FOREIGN KEY (principal_id)
            REFERENCES principal (id) ON DELETE CASCADE,
        CONSTRAINT fk_ticket_sender_block_source_ticket_id_ticket FOREIGN KEY (source_ticket_id)
            REFERENCES ticket (id) ON DELETE SET NULL,
        CONSTRAINT fk_ticket_sender_block_created_by_principal FOREIGN KEY (created_by)
            REFERENCES principal (id) ON DELETE SET NULL
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_ticket_sender_block_email "
    "ON ticket_sender_block (email) WHERE email IS NOT NULL",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_ticket_sender_block_principal "
    "ON ticket_sender_block (principal_id) WHERE principal_id IS NOT NULL",
    "ALTER TABLE attachment ADD COLUMN IF NOT EXISTS ticket_id uuid "
    "CONSTRAINT fk_attachment_ticket_id_ticket REFERENCES ticket (id) ON DELETE CASCADE",
    "ALTER TABLE attachment ADD COLUMN IF NOT EXISTS ticket_note_id uuid "
    "CONSTRAINT fk_attachment_ticket_note_id_ticket_note REFERENCES ticket_note (id) "
    "ON DELETE CASCADE",
    "CREATE INDEX IF NOT EXISTS ix_attachment_ticket_id ON attachment (ticket_id)",
    "CREATE INDEX IF NOT EXISTS ix_attachment_ticket_note_id ON attachment (ticket_note_id)",
    *_checks("attachment", "draft_xor_application", _ATTACHMENT_OWNER_OLD),
    *_link_checks(_LINK_KINDS_OLD),
    *_checks("paperless_filing", "kind", f"kind IN ({_listed((*_FILING_KINDS, 'ticket_file'))})"),
    "ALTER TABLE todo_board DROP CONSTRAINT IF EXISTS ck_todo_board_owner",
    "ALTER TABLE todo_board ADD COLUMN IF NOT EXISTS permission text",
    *_checks("todo_board", "kind", "kind IN ('team', 'personal', 'permission', 'free')"),
    *_checks("todo_board", "owner", _BOARD_OWNER_OLD),
)


def downgrade() -> None:
    """Downgrade the schema from this revision: the empty tables, columns and checks."""
    for stmt in _RESTORE:
        op.execute(stmt)
