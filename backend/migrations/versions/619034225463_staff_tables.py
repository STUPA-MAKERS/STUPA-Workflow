"""The tables of the feature Personal (spec 003604, 003605, 003610, 003611, 003619, 003628).

Revision ID: 619034225463
Revises: 2aeaa5a457ec
Create Date: 2026-12-17

The upgrade makes the eleven ``staff_*`` tables. A fresh database already has them from
the ``create_all`` of the baseline, so the upgrade makes no table there. The upgrade
gives the role ``admin`` of the root team the key ``org.admin.staff.manage``, as it
holds each key of the area ``admin`` (spec 003539). It does not give the three
``org.staff.*`` keys (spec 003601). The downgrade drops the tables with their data and
takes the four keys from each role.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "619034225463"
down_revision: str | None = "2aeaa5a457ec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_GRANT = """
INSERT INTO team_role_permission (role_id, permission)
SELECT r.id, 'org.admin.staff.manage'
FROM team_role r JOIN team t ON t.id = r.team_id
WHERE t.is_root AND r.key = 'admin'
ON CONFLICT DO NOTHING
"""


def upgrade() -> None:
    """Make the tables, unless the baseline already made them."""
    op.execute(_GRANT)
    if sa.inspect(op.get_bind()).has_table("staff_employment"):
        return
    op.create_table(
        "staff_absence_kind",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("effect", sa.Text(), nullable=False),
        sa.Column("needs_decision", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "effect IN ('vacation', 'time_off', 'ist_equals_soll', 'none')",
            name=op.f("ck_staff_absence_kind_effect"),
        ),
        sa.CheckConstraint(
            "length(btrim(name)) BETWEEN 1 AND 100", name=op.f("ck_staff_absence_kind_name")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_absence_kind")),
    )
    op.create_table(
        "staff_free_day",
        sa.Column("on_date", sa.Date(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("half", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("removed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("length(name) <= 100", name=op.f("ck_staff_free_day_name")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_free_day")),
        sa.UniqueConstraint("on_date", name=op.f("uq_staff_free_day_on_date")),
    )
    op.create_table(
        "staff_settings",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("region", sa.Text(), nullable=True),
        sa.Column("first_work", sa.Integer(), server_default="360", nullable=False),
        sa.Column("first_break", sa.Integer(), server_default="30", nullable=False),
        sa.Column("second_work", sa.Integer(), server_default="540", nullable=False),
        sa.Column("second_break", sa.Integer(), server_default="45", nullable=False),
        sa.Column("day_work", sa.Integer(), server_default="600", nullable=False),
        sa.Column("retention_years", sa.SmallInteger(), server_default="2", nullable=False),
        sa.Column(
            "hints",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "preset_years",
            postgresql.ARRAY(sa.Integer()),
            server_default=sa.text("'{}'::integer[]"),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_staff_settings_one_row")),
        sa.CheckConstraint("retention_years >= 1", name=op.f("ck_staff_settings_retention")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_settings")),
    )
    op.create_table(
        "staff_employment",
        sa.Column("principal_id", sa.Uuid(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "ends_on IS NULL OR ends_on >= starts_on", name=op.f("ck_staff_employment_span")
        ),
        sa.ForeignKeyConstraint(
            ["principal_id"],
            ["principal.id"],
            name=op.f("fk_staff_employment_principal_id_principal"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_employment")),
        sa.UniqueConstraint("principal_id", name=op.f("uq_staff_employment_principal_id")),
    )
    op.create_table(
        "staff_absence",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("kind_id", sa.Uuid(), nullable=False),
        sa.Column("first_day", sa.Date(), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=False),
        sa.Column("first_half", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("last_half", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("certificate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=True),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "state IN ('requested', 'approved', 'rejected', 'withdrawn', 'cancelled')",
            name=op.f("ck_staff_absence_state"),
        ),
        sa.CheckConstraint("last_day >= first_day", name=op.f("ck_staff_absence_span")),
        sa.CheckConstraint(
            "reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 500",
            name=op.f("ck_staff_absence_reason"),
        ),
        sa.CheckConstraint(
            "remark IS NULL OR length(remark) <= 500", name=op.f("ck_staff_absence_remark")
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["principal.id"],
            name=op.f("fk_staff_absence_decided_by_principal"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_absence_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["kind_id"],
            ["staff_absence_kind.id"],
            name=op.f("fk_staff_absence_kind_id_staff_absence_kind"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["principal.id"],
            name=op.f("fk_staff_absence_requested_by_principal"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_absence")),
    )
    op.create_index(
        "ix_staff_absence_span",
        "staff_absence",
        ["employment_id", "first_day", "last_day"],
        unique=False,
    )
    op.create_index("ix_staff_absence_state", "staff_absence", ["state"], unique=False)
    op.create_table(
        "staff_correction",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("on_date", sa.Date(), nullable=False),
        sa.Column("credit_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "vacation_days", sa.Numeric(precision=5, scale=1), server_default="0", nullable=False
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(reason)) BETWEEN 1 AND 500", name=op.f("ck_staff_correction_reason")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["principal.id"],
            name=op.f("fk_staff_correction_created_by_principal"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_correction_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_correction")),
    )
    op.create_index(
        "ix_staff_correction_date", "staff_correction", ["employment_id", "on_date"], unique=False
    )
    op.create_table(
        "staff_entitlement",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("days", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("days >= 0", name=op.f("ck_staff_entitlement_days")),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_entitlement_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_entitlement")),
        sa.UniqueConstraint("employment_id", "year", name="uq_staff_entitlement_year"),
    )
    op.create_table(
        "staff_start_value",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("on_date", sa.Date(), nullable=False),
        sa.Column("credit_minutes", sa.Integer(), nullable=False),
        sa.Column("vacation_days", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_start_value_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_start_value")),
        sa.UniqueConstraint("employment_id", "on_date", name="uq_staff_start_value_date"),
    )
    op.create_table(
        "staff_time_entry",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("begins_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("break_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("auto_end", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "ends_at IS NULL OR "
            "(ends_at > begins_at AND ends_at <= begins_at + interval '24 hours')",
            name=op.f("ck_staff_time_entry_span"),
        ),
        sa.CheckConstraint("break_minutes >= 0", name=op.f("ck_staff_time_entry_break")),
        sa.CheckConstraint(
            "remark IS NULL OR length(remark) <= 500", name=op.f("ck_staff_time_entry_remark")
        ),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_time_entry_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_time_entry")),
    )
    op.create_index(
        "ix_staff_time_entry_day", "staff_time_entry", ["employment_id", "day"], unique=False
    )
    op.create_index(
        "uq_staff_time_entry_open",
        "staff_time_entry",
        ["employment_id"],
        unique=True,
        postgresql_where=sa.text("ends_at IS NULL"),
    )
    op.create_table(
        "staff_value_set",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("soll_minutes", postgresql.ARRAY(sa.Integer()), nullable=False),
        sa.Column("vacation_days", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "0 <= ALL(soll_minutes) AND 1440 >= ALL(soll_minutes)",
            name=op.f("ck_staff_value_set_soll"),
        ),
        sa.CheckConstraint("cardinality(soll_minutes) = 7", name=op.f("ck_staff_value_set_week")),
        sa.CheckConstraint("vacation_days >= 0", name=op.f("ck_staff_value_set_vacation")),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_value_set_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_value_set")),
        sa.UniqueConstraint("employment_id", "valid_from", name="uq_staff_value_set_from"),
    )
    op.create_table(
        "staff_month",
        sa.Column("employment_id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("month", sa.SmallInteger(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("closed_by", sa.Uuid(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signed_by", sa.Uuid(), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "state IN ('open', 'closed', 'signed_off')", name=op.f("ck_staff_month_state")
        ),
        sa.CheckConstraint("month BETWEEN 1 AND 12", name=op.f("ck_staff_month_month")),
        sa.CheckConstraint(
            "reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 500",
            name=op.f("ck_staff_month_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["closed_by"],
            ["principal.id"],
            name=op.f("fk_staff_month_closed_by_principal"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_staff_month_document_id_document"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["employment_id"],
            ["staff_employment.id"],
            name=op.f("fk_staff_month_employment_id_staff_employment"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["signed_by"],
            ["principal.id"],
            name=op.f("fk_staff_month_signed_by_principal"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_month")),
        sa.UniqueConstraint("employment_id", "year", "month", name="uq_staff_month"),
    )


def downgrade() -> None:
    """Drop the tables with their data and take the four keys from each role."""
    op.execute(
        "DELETE FROM team_role_permission "
        "WHERE permission LIKE 'org.staff.%' OR permission = 'org.admin.staff.manage'"
    )
    op.drop_table("staff_month")
    op.drop_table("staff_value_set")
    op.drop_index(
        "uq_staff_time_entry_open",
        table_name="staff_time_entry",
        postgresql_where=sa.text("ends_at IS NULL"),
    )
    op.drop_index("ix_staff_time_entry_day", table_name="staff_time_entry")
    op.drop_table("staff_time_entry")
    op.drop_table("staff_start_value")
    op.drop_table("staff_entitlement")
    op.drop_index("ix_staff_correction_date", table_name="staff_correction")
    op.drop_table("staff_correction")
    op.drop_index("ix_staff_absence_state", table_name="staff_absence")
    op.drop_index("ix_staff_absence_span", table_name="staff_absence")
    op.drop_table("staff_absence")
    op.drop_table("staff_employment")
    op.drop_table("staff_settings")
    op.drop_table("staff_free_day")
    op.drop_table("staff_absence_kind")
