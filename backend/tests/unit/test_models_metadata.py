"""Introspect the metadata of the DB core without a database.

The tests check the tables, the FK ON DELETE rules, the partial unique indexes and the
GIN index in `Base.metadata`. They also check the table constraints. This
metadata is the single source for Alembic.
"""

from __future__ import annotations

import pytest
from sqlalchemy import ForeignKeyConstraint, Index, Table, UniqueConstraint

import app.models  # noqa: F401  — populates Base.metadata
from app.db import Base

EXPECTED_TABLES = {
    "team",
    "team_meeting_settings",
    "application_type",
    "form_version",
    "form_field",
    "flow_version",
    "state",
    "transition",
    "application",
    "applicant",
    "submission_version",
    "status_event",
    "principal",
    "team_role",
    "team_role_permission",
    "team_membership",
    "oidc_mapping",
}


def _table(name: str) -> Table:
    return Base.metadata.tables[name]


def _index(table: str, name: str) -> Index:
    idx = next((i for i in _table(table).indexes if i.name == name), None)
    assert idx is not None, f"index {name} fehlt auf {table}"
    return idx


def test_all_core_tables_registered() -> None:
    assert set(Base.metadata.tables) >= EXPECTED_TABLES


def test_uuid_pk_with_gen_random_uuid_default() -> None:
    pk = _table("team").c.id
    assert pk.primary_key
    assert "gen_random_uuid()" in str(pk.server_default.arg)  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("table", "column", "referred", "ondelete"),
    [
        ("form_field", "form_version_id", "form_version", "CASCADE"),
        ("state", "flow_version_id", "flow_version", "CASCADE"),
        ("transition", "flow_version_id", "flow_version", "CASCADE"),
        ("applicant", "application_id", "application", "CASCADE"),
        ("submission_version", "application_id", "application", "CASCADE"),
        ("status_event", "application_id", "application", "CASCADE"),
        ("team_role_permission", "role_id", "team_role", "CASCADE"),
        ("team_membership", "principal_id", "principal", "CASCADE"),
    ],
)
def test_fk_ondelete(table: str, column: str, referred: str, ondelete: str) -> None:
    fk = next(fk for fk in _table(table).c[column].foreign_keys)
    assert fk.column.table.name == referred
    assert fk.ondelete == ondelete


def test_applicant_is_one_to_one() -> None:
    col = _table("applicant").c.application_id
    assert col.unique is True


def test_partial_unique_one_active_form_version() -> None:
    idx = _index("form_version", "uq_form_version_one_active_per_type")
    assert idx.unique
    assert "active" in str(idx.dialect_options["postgresql"]["where"])


def test_partial_unique_one_active_flow_version() -> None:
    """Keep exactly one global flow active, because there are no per-type flows."""
    idx = _index("flow_version", "uq_flow_version_one_active_global")
    assert idx.unique
    assert "active" in str(idx.dialect_options["postgresql"]["where"])


def test_partial_unique_one_initial_state_per_flow() -> None:
    idx = _index("state", "uq_state_one_initial_per_flow")
    assert idx.unique
    assert "is_initial" in str(idx.dialect_options["postgresql"]["where"])


def test_application_data_has_gin_index() -> None:
    idx = _index("application", "ix_application_data")
    assert idx.dialect_options["postgresql"]["using"] == "gin"
    assert idx.dialect_options["postgresql"]["ops"] == {"data": "jsonb_path_ops"}


def test_application_filterable_fk_indexes() -> None:
    names = {i.name for i in _table("application").indexes}
    assert {
        "ix_application_current_state_id",
        "ix_application_gremium_id",
        "ix_application_type_id",
        "ix_application_created_at",
    } <= names


def test_state_has_color_column() -> None:
    cols = {c.name for c in _table("state").columns}
    assert "color" in cols
    assert "category" not in cols


def test_old_role_tables_are_gone() -> None:
    """No model holds one of the eleven old tables (spec 003564)."""
    old = {
        "gremium_role",
        "gremium_membership",
        "gremium_membership_mapping",
        "gremium_role_mapping",
        "delegation_substitute",
        "gremium_info",
        "role",
        "role_permission",
        "role_assignment",
        "group_mapping",
        "team_member",
    }
    assert not old & set(Base.metadata.tables)


def test_role_permission_composite_pk() -> None:
    pk = _table("team_role_permission").primary_key
    assert {c.name for c in pk.columns} == {"role_id", "permission"}


def test_versioned_unique_constraints() -> None:
    """Check the unique constraints of the versioned tables.

    The global flow is unique by ``version`` alone.
    """
    for table, cols in [
        ("form_version", {"application_type_id", "version"}),
        ("flow_version", {"version"}),
        ("submission_version", {"application_id", "version"}),
        ("form_field", {"form_version_id", "key"}),
        ("state", {"flow_version_id", "key"}),
    ]:
        uniques = [c for c in _table(table).constraints if isinstance(c, UniqueConstraint)]
        assert any({col.name for col in u.columns} == cols for u in uniques), (
            f"UNIQUE{tuple(cols)} fehlt auf {table}"
        )


def test_circular_fk_uses_alter() -> None:
    """Break the circular foreign key between application_type and form_version with use_alter.

    flow_version does not bind to a type.
    """
    circular = [
        c
        for c in _table("application_type").constraints
        if isinstance(c, ForeignKeyConstraint)
        and c.elements[0].column.table.name in {"form_version", "flow_version"}
    ]
    assert {fk.elements[0].column.table.name for fk in circular} == {"form_version"}
    assert all(fk.use_alter for fk in circular)


MODEL_MODULES = {
    "team_meeting_settings": "app.modules.teams.models",
    "application_type": "app.modules.application_types.models",
    "webhook": "app.modules.webhooks.models",
    "webhook_delivery": "app.modules.webhooks.models",
    "cd_variant": "app.modules.site_config.models",
    "cd_variant_logo": "app.modules.site_config.models",
    "site_config_version": "app.modules.site_config.models",
    "pdf_asset": "app.modules.site_config.models",
}


def test_model_in_module_of_its_subject() -> None:
    """Each model is in the module of its subject (spec 000645)."""
    modules = {
        mapper.local_table.name: mapper.class_.__module__
        for mapper in Base.registry.mappers
        if isinstance(mapper.local_table, Table)
    }
    assert {table: modules[table] for table in MODEL_MODULES} == MODEL_MODULES
    assert {
        table for table, module in modules.items() if module == "app.modules.site_config.models"
    } == {"cd_variant", "cd_variant_logo", "pdf_asset", "site_config_version"}
    assert not [module for module in modules.values() if module.startswith("app.modules.admin.")]
