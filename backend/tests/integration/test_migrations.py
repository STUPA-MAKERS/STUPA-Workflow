"""Integration tests for the Alembic migrations and DB constraints on a real Postgres 16.

Upgrade and downgrade run clean. The partial unique indexes for the
active form version and the initial state hold. The GIN index exists. The seed creates
the default roles. A deleted application cascades to its applicant rows.
"""

from __future__ import annotations

import importlib.util
import json
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from tests._support.migrations import LAST_OLD_ROLE_TABLES as _LAST_OLD_ROLE_TABLES
from tests._support.migrations import down as _down


@pytest.fixture(autouse=True)
def _back_to_head(alembic_cfg: Config) -> Iterator[None]:
    """Each test ends at the head, the revision that the next test expects."""
    yield
    command.upgrade(alembic_cfg, "head")


def _new_type(conn) -> str:
    return conn.execute(
        text("INSERT INTO application_type (key) VALUES (:k) RETURNING id"),
        {"k": "t-" + str(conn.execute(text("SELECT gen_random_uuid()")).scalar())},
    ).scalar_one()


def test_upgrade_and_downgrade_clean(alembic_cfg: Config, engine: Engine) -> None:
    """Run the round trip head, base, head; the fixture already upgraded to head."""
    command.downgrade(alembic_cfg, "base")
    with engine.connect() as conn:
        remaining = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema='public' AND table_name='application'"
            )
        ).scalar_one()
    assert remaining == 0
    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM application")).scalar_one() == 0


def test_seed_default_roles(engine: Engine) -> None:
    with engine.connect() as conn:
        keys = {r[0] for r in conn.execute(text("SELECT key FROM team_role")).fetchall()}
        admin_perms = conn.execute(
            text(
                "SELECT count(*) FROM team_role_permission rp JOIN team_role r "
                "ON r.id=rp.role_id WHERE r.key='admin'"
            )
        ).scalar_one()
    assert {"admin", "member", "manager", "protocol", "finance"} <= keys
    assert admin_perms >= 10


def test_partial_unique_one_active_form_version(engine: Engine) -> None:
    with engine.begin() as conn:
        type_id = _new_type(conn)
        conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version, active) "
                "VALUES (:t, 1, true)"
            ),
            {"t": type_id},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version, active) "
                "VALUES (:t, 2, true)"
            ),
            {"t": type_id},
        )


def test_partial_unique_one_initial_state(engine: Engine) -> None:
    with engine.begin() as conn:
        fv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id"),
        ).scalar_one()
        conn.execute(
            text("INSERT INTO state (flow_version_id, key, is_initial) VALUES (:f, 'a', true)"),
            {"f": fv},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text("INSERT INTO state (flow_version_id, key, is_initial) VALUES (:f, 'b', true)"),
            {"f": fv},
        )


def test_state_color_column(engine: Engine) -> None:
    with engine.begin() as conn:
        fv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id"),
        ).scalar_one()
        color = conn.execute(
            text(
                "INSERT INTO state (flow_version_id, key, color) "
                "VALUES (:f, 'x', '#4a90d9') RETURNING color"
            ),
            {"f": fv},
        ).scalar_one()
    assert color == "#4a90d9"


def test_gin_index_on_application_data(engine: Engine) -> None:
    with engine.connect() as conn:
        indexdef = conn.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname='ix_application_data'")
        ).scalar_one()
    assert "gin" in indexdef.lower()
    assert "jsonb_path_ops" in indexdef


def test_applicant_cascade_on_application_delete(engine: Engine) -> None:
    with engine.begin() as conn:
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id"),
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                "VALUES (:t, :fv, :flv) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO applicant (application_id, email) VALUES (:a, 'x@example.org')"),
            {"a": app_id},
        )
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM application WHERE id=:a"), {"a": app_id})
    with engine.connect() as conn:
        left = conn.execute(text("SELECT count(*) FROM applicant")).scalar_one()
    assert left == 0


def test_citext_email_case_insensitive(engine: Engine) -> None:
    with engine.begin() as conn:
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id"),
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                "VALUES (:t, :fv, :flv) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO applicant (application_id, email) VALUES (:a, 'Foo@Bar.DE')"),
            {"a": app_id},
        )
    with engine.connect() as conn:
        hit = conn.execute(
            text("SELECT count(*) FROM applicant WHERE email = 'foo@bar.de'")
        ).scalar_one()
    assert hit == 1


def test_drop_type_flows_repairs_legacy_duplicates(engine: Engine) -> None:
    """Migration 0019 repairs legacy data from the per-type era.

    The migration repairs several active flows and duplicate version numbers. It does
    not fail on the partial unique index. The global flow (application_type_id IS NULL)
    stays the active one.
    """
    path = (
        Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0019_drop_type_flows.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0019", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    with engine.begin() as conn:
        conn.execute(text("DROP INDEX IF EXISTS uq_flow_version_one_active_global"))
        conn.execute(
            text("ALTER TABLE flow_version DROP CONSTRAINT IF EXISTS flow_version_version_key")
        )
        conn.execute(
            text("ALTER TABLE flow_version DROP CONSTRAINT IF EXISTS uq_flow_version_version")
        )
        conn.execute(
            text("ALTER TABLE flow_version ADD COLUMN IF NOT EXISTS application_type_id uuid")
        )
        type_id = _new_type(conn)
        conn.execute(
            text(
                "INSERT INTO flow_version (version, active, application_type_id) "
                "VALUES (1, true, :t), (2, false, NULL)"
            ),
            {"t": type_id},
        )
        global_id = conn.execute(
            text(
                "INSERT INTO flow_version (version, active, application_type_id) "
                "VALUES (1, true, NULL) RETURNING id"
            )
        ).scalar_one()

    with engine.begin() as conn:
        for stmt in mod._UPGRADE:
            conn.execute(text(stmt))

    with engine.connect() as conn:
        actives = conn.execute(text("SELECT id FROM flow_version WHERE active")).scalars().all()
        versions = sorted(conn.execute(text("SELECT version FROM flow_version")).scalars())
        has_type_col = conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'flow_version' "
                "AND column_name = 'application_type_id')"
            )
        ).scalar_one()
    assert actives == [global_id]
    assert versions == [1, 2, 3]
    assert has_type_col is False


def test_split_oidc_mappings_converts_gremium_group_mappings(
    alembic_cfg: Config, engine: Engine
) -> None:
    """Migration 14ed7a68a641 splits one gremium group mapping into two links.

    The group becomes a member of the gremium. It keeps its role through a role mapping,
    unless the role is the forced `member`. A global mapping with a gremium scope goes.
    """
    _down(alembic_cfg, engine, "097f61e33e3c")
    with engine.begin() as conn:
        gid = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', 'g-split') RETURNING id")
        ).scalar_one()
        member, board = (
            conn.execute(
                text("INSERT INTO gremium_role (gremium_id, key) VALUES (:g, :k) RETURNING id"),
                {"g": gid, "k": key},
            ).scalar_one()
            for key in ("member", "vorstand")
        )
        conn.execute(
            text(
                "INSERT INTO gremium_group_mapping (gremium_id, gremium_role_id, oidc_group) "
                "VALUES (:g, :m, 'g-members'), (:g, :b, 'g-board')"
            ),
            {"g": gid, "m": member, "b": board},
        )
        role = conn.execute(text("SELECT id FROM role WHERE key = 'member'")).scalar_one()
        conn.execute(
            text(
                "INSERT INTO group_mapping (oidc_group, role_id, gremium_id) "
                "VALUES ('global', :r, NULL), ('scoped', :r, :g)"
            ),
            {"r": role, "g": gid},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        memberships = (
            conn.execute(
                text("SELECT oidc_group FROM gremium_membership_mapping WHERE gremium_id = :g"),
                {"g": gid},
            )
            .scalars()
            .all()
        )
        roles = conn.execute(
            text("SELECT gremium_role_id, oidc_group FROM gremium_role_mapping")
        ).all()
        globals_ = conn.execute(text("SELECT oidc_group FROM group_mapping")).scalars().all()
        old = conn.execute(text("SELECT to_regclass('gremium_group_mapping')")).scalar_one()
    assert sorted(memberships) == ["g-board", "g-members"]
    assert [(r[0], r[1]) for r in roles] == [(board, "g-board")]
    assert globals_ == ["global"]
    assert old is None


def test_drop_global_meeting_permissions(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 3a0b9672fcba drops the superseded global meeting keys.

    The upgrade gives `protocol.finalize` to the forced gremium roles `vorstand` and
    `manager` only, and deletes the three global keys from every role. The downgrade
    restores the seed grants and takes `protocol.finalize` off every gremium role.

    The test stops at 3a0b9672fcba, because b0c8fd389e10 also gives the key to ``schrift``.
    The downgrade is lossy by design: a custom role does not get its key back. A second
    upgrade adds the key exactly once.
    """
    _down(alembic_cfg, engine, "14ed7a68a641")
    with engine.begin() as conn:
        gid = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', 'g-drop-meet') RETURNING id")
        ).scalar_one()
        for key, perms in (
            ("vorstand", '["session.manage", "protocol.write"]'),
            ("manager", '["session.manage"]'),
            ("member", '["vote.cast"]'),
            ("schrift", '["session.manage", "protocol.write"]'),
        ):
            conn.execute(
                text(
                    "INSERT INTO gremium_role (gremium_id, key, permissions) "
                    "VALUES (:g, :k, CAST(:p AS jsonb))"
                ),
                {"g": gid, "k": key, "p": perms},
            )
        custom = conn.execute(
            text("INSERT INTO role (key) VALUES ('sitzungsdienst') RETURNING id")
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO role_permission (role_id, permission) VALUES "
                "(:r, 'meeting.manage'), (:r, 'application.read')"
            ),
            {"r": custom},
        )

    def _gremium_perms(conn) -> dict[str, list[str]]:
        rows = conn.execute(
            text("SELECT key, permissions FROM gremium_role WHERE gremium_id = :g"),
            {"g": gid},
        ).all()
        return {r[0]: list(r[1]) for r in rows}

    def _dropped(conn) -> list[tuple[str, str]]:
        return [
            (r[0], r[1])
            for r in conn.execute(
                text(
                    "SELECT r.key, rp.permission FROM role_permission rp "
                    "JOIN role r ON r.id = rp.role_id WHERE rp.permission IN "
                    "('meeting.manage', 'protocol.finalize', 'application.create') "
                    "ORDER BY r.key, rp.permission"
                )
            ).all()
        ]

    command.upgrade(alembic_cfg, "3a0b9672fcba")
    with engine.connect() as conn:
        perms = _gremium_perms(conn)
        dropped = _dropped(conn)
        kept = (
            conn.execute(
                text("SELECT permission FROM role_permission WHERE role_id = :r"), {"r": custom}
            )
            .scalars()
            .all()
        )
    assert "protocol.finalize" in perms["vorstand"]
    assert "protocol.finalize" in perms["manager"]
    assert "protocol.finalize" not in perms["member"]
    assert "protocol.finalize" not in perms["schrift"]
    assert dropped == []
    assert kept == ["application.read"]

    command.downgrade(alembic_cfg, "14ed7a68a641")
    with engine.connect() as conn:
        perms = _gremium_perms(conn)
        restored = _dropped(conn)
    assert all("protocol.finalize" not in p for p in perms.values())
    assert ("manager", "meeting.manage") in restored
    assert ("admin", "protocol.finalize") in restored
    assert ("protocol", "meeting.manage") in restored
    assert all(key != "sitzungsdienst" for key, _ in restored)

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        perms = _gremium_perms(conn)
    assert perms["vorstand"].count("protocol.finalize") == 1


def test_drop_global_vote_permissions(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration b0c8fd389e10 drops the global `vote.cast` and `vote.manage`.

    The upgrade reports the votes without a gremium as eligible group and the
    application votes of another gremium, and keeps them. It deletes the two keys
    from every global role, and gives `protocol.finalize` to each gremium role with
    `session.manage`. The downgrade restores the seed grants of 0002 and keeps
    `protocol.finalize`.

    The report is read from stderr, because ``env.py`` runs ``fileConfig``, which resets the
    handlers of the alembic loggers, and the console handler of ``alembic.ini`` writes to
    stderr. ``head`` also runs the to-do migration, which grants ``todo.write`` to every
    gremium role, so the comparison leaves the to-do grants out and checks them on their
    own.
    """
    _down(alembic_cfg, engine, "3a0b9672fcba")
    with engine.begin() as conn:
        gid = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', 'g-drop-vote') RETURNING id")
        ).scalar_one()
        for key, perms in (
            ("sitzungsleitung", '["session.manage", "protocol.write"]'),
            ("schrift", '["protocol.write"]'),
            ("vorsitz", '["session.manage", "protocol.finalize"]'),
        ):
            conn.execute(
                text(
                    "INSERT INTO gremium_role (gremium_id, key, permissions) "
                    "VALUES (:g, :k, CAST(:p AS jsonb))"
                ),
                {"g": gid, "k": key, "p": perms},
            )
        other = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('O', 'o-drop-vote') RETURNING id")
        ).scalar_one()
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id")
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id, "
                "gremium_id) VALUES (:t, :fv, :flv, :g) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv, "g": gid},
        ).scalar_one()
        free_vote = conn.execute(
            text(
                "INSERT INTO vote (eligible_group, config, status) "
                "VALUES ('stupa', '{}'::jsonb, 'closed') RETURNING id"
            )
        ).scalar_one()
        foreign_vote = conn.execute(
            text(
                "INSERT INTO vote (application_id, eligible_group, config, status) "
                "VALUES (:a, :g, '{}'::jsonb, 'draft') RETURNING id"
            ),
            {"a": app_id, "g": str(other)},
        ).scalar_one()
        good_vote = conn.execute(
            text(
                "INSERT INTO vote (application_id, eligible_group, config, status) "
                "VALUES (:a, :g, '{}'::jsonb, 'draft') RETURNING id"
            ),
            {"a": app_id, "g": str(gid)},
        ).scalar_one()
        custom = conn.execute(
            text("INSERT INTO role (key) VALUES ('wahlleitung') RETURNING id")
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO role_permission (role_id, permission) VALUES "
                "(:r, 'vote.manage'), (:r, 'application.read')"
            ),
            {"r": custom},
        )

    def _gremium_perms(conn) -> dict[str, list[str]]:
        rows = conn.execute(
            text("SELECT key, permissions FROM gremium_role WHERE gremium_id = :g"),
            {"g": gid},
        ).all()
        return {r[0]: list(r[1]) for r in rows}

    def _dropped(conn) -> list[tuple[str, str]]:
        return [
            (r[0], r[1])
            for r in conn.execute(
                text(
                    "SELECT r.key, rp.permission FROM role_permission rp "
                    "JOIN role r ON r.id = rp.role_id "
                    "WHERE rp.permission IN ('vote.cast', 'vote.manage') "
                    "ORDER BY r.key, rp.permission"
                )
            ).all()
        ]

    capfd.readouterr()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    report = capfd.readouterr().err
    with engine.connect() as conn:
        dropped = _dropped(conn)
        kept = (
            conn.execute(
                text("SELECT permission FROM role_permission WHERE role_id = :r"), {"r": custom}
            )
            .scalars()
            .all()
        )
        votes = set(conn.execute(text("SELECT id FROM vote")).scalars().all())
        perms = _gremium_perms(conn)
    assert dropped == []
    todo = {"todo.write", "todo.configure"}
    stripped = {key: [p for p in ps if p not in todo] for key, ps in perms.items()}
    assert stripped["sitzungsleitung"] == ["session.manage", "protocol.write", "protocol.finalize"]
    assert stripped["schrift"] == ["protocol.write"]
    assert stripped["vorsitz"] == ["session.manage", "protocol.finalize"]
    assert all("todo.write" in perms[key] for key in ("sitzungsleitung", "schrift", "vorsitz"))
    assert kept == ["application.read"]
    assert {free_vote, foreign_vote, good_vote} <= votes
    assert str(free_vote) in report
    assert str(foreign_vote) in report
    assert str(good_vote) not in report
    assert "'wahlleitung' loses the permission(s): vote.manage" in report

    command.downgrade(alembic_cfg, "3a0b9672fcba")
    with engine.connect() as conn:
        restored = _dropped(conn)
    assert ("admin", "vote.cast") in restored
    assert ("admin", "vote.manage") in restored
    assert ("manager", "vote.manage") in restored
    assert ("member", "vote.cast") in restored
    assert all(key != "wahlleitung" for key, _ in restored)
    with engine.connect() as conn:
        perms = _gremium_perms(conn)
    assert "protocol.finalize" in perms["sitzungsleitung"]

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        assert _dropped(conn) == []
        perms = _gremium_perms(conn)
    assert perms["sitzungsleitung"].count("protocol.finalize") == 1
    assert perms["vorsitz"].count("protocol.finalize") == 1
    assert "protocol.finalize" not in perms["schrift"]


def test_drop_vote_notification_kind(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration 1a9feecb23a5 drops the dead kinds `vote` and `role_change`.

    The upgrade deletes their preference rows and the stored overrides of the role
    mail templates, and logs each deleted template. It keeps every other row. The
    downgrade changes nothing.

    The test cleans up ``principal`` and ``mail_template`` itself, because they are not in
    the truncate list of the fixture.
    """
    _down(alembic_cfg, engine, "b0c8fd389e10")
    with engine.begin() as conn:
        pid = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"mig-kind-{uuid.uuid4()}"},
        ).scalar_one()
        for kind in ("vote", "role_change", "comment"):
            conn.execute(
                text(
                    "INSERT INTO notification_preference (principal_id, kind, enabled) "
                    "VALUES (:p, :k, false)"
                ),
                {"p": pid, "k": kind},
            )
        for key in ("role_assigned", "role_revoked", "meeting_created"):
            conn.execute(
                text("INSERT INTO mail_template (key) VALUES (:k) ON CONFLICT DO NOTHING"),
                {"k": key},
            )

    capfd.readouterr()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    report = capfd.readouterr().err
    with engine.connect() as conn:
        kinds = set(
            conn.execute(
                text("SELECT kind FROM notification_preference WHERE principal_id = :p"),
                {"p": pid},
            ).scalars()
        )
        keys = set(conn.execute(text("SELECT key FROM mail_template")).scalars())
    assert kinds == {"comment"}
    assert "role_assigned" not in keys
    assert "role_revoked" not in keys
    assert "meeting_created" in keys
    assert "'role_assigned'" in report
    assert "'role_revoked'" in report

    command.downgrade(alembic_cfg, "b0c8fd389e10")
    with engine.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM notification_preference WHERE principal_id = :p"),
                {"p": pid},
            ).scalar_one()
            == 1
        )
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM principal WHERE id = :p"), {"p": pid})
        conn.execute(text("DELETE FROM mail_template WHERE key = 'meeting_created'"))


def test_vote_closed_at_backfill_and_allow_change_strip(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration 863a6833fea5 adds `vote.closed_at`.

    The upgrade backfills `closed_at` from the `status_change` audit entry of the result
    branch, at or after the open time, and keeps NULL where the audit log has no such
    entry. It removes `allowChange` from every vote config and reports the meeting
    votes with the result `tie`. The downgrade drops the column.

    Of two status changes of the branch, one before the open (an older vote of the same
    application) and the real one, the backfill takes the first at or after the open time.
    """
    _down(alembic_cfg, engine, "1a9feecb23a5")
    with engine.begin() as conn:
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id")
        ).scalar_one()
        voting, approved = (
            conn.execute(
                text("INSERT INTO state (flow_version_id, key) VALUES (:f, :k) RETURNING id"),
                {"f": flv, "k": key},
            ).scalar_one()
            for key in ("voting", "approved")
        )
        branch = conn.execute(
            text(
                "INSERT INTO transition (flow_version_id, from_state_id, to_state_id, "
                "branch) VALUES (:f, :a, :b, 'pass') RETURNING id"
            ),
            {"f": flv, "a": voting, "b": approved},
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                "VALUES (:t, :fv, :flv) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv},
        ).scalar_one()

        def _vote(status: str, config: str, **cols: object) -> uuid.UUID:
            names = ", ".join(["eligible_group", "config", "status", *cols])
            values = ", ".join([":g", "CAST(:c AS jsonb)", ":s", *(f":{k}" for k in cols)])
            return conn.execute(
                text(f"INSERT INTO vote ({names}) VALUES ({values}) RETURNING id"),
                {"g": "g", "c": config, "s": status, **cols},
            ).scalar_one()

        opened = "2026-06-01 10:00:00+00"
        fired = _vote(
            "closed",
            '{"options": ["yes", "no"], "majorityRule": "simple", "allowChange": false}',
            application_id=app_id,
            result_branch_transition_id=branch,
            opens_at=opened,
            result="passed",
        )
        no_audit = _vote(
            "closed",
            '{"options": ["yes", "no"], "majorityRule": "simple"}',
            application_id=app_id,
            opens_at=opened,
            result="rejected",
        )
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-closed-at-{uuid.uuid4()}"},
        ).scalar_one()
        meeting = conn.execute(
            text("INSERT INTO meeting (gremium_id, title) VALUES (:g, 'M') RETURNING id"),
            {"g": gremium},
        ).scalar_one()
        tie = _vote(
            "closed",
            '{"options": ["yes", "no"], "majorityRule": "simple", "allowChange": true}',
            meeting_id=meeting,
            result="tie",
        )
        running = _vote("open", '{"options": ["yes", "no"], "majorityRule": "simple"}')
        for at in ("2026-05-01 09:00:00+00", "2026-06-01 10:07:00+00", "2026-06-01 11:00:00+00"):
            conn.execute(
                text(
                    "INSERT INTO audit_entry (actor, action, target_type, target_id, at, "
                    "data, hash) VALUES ('mgr', 'status_change', 'application', :a, "
                    ":at, CAST(:d AS jsonb), '\\x00')"
                ),
                {"a": str(app_id), "at": at, "d": f'{{"transitionId": "{branch}"}}'},
            )

    capfd.readouterr()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    report = capfd.readouterr().err
    with engine.connect() as conn:
        rows = {
            r[0]: (r[1], r[2])
            for r in conn.execute(text("SELECT id, closed_at, config FROM vote")).all()
        }
    closed_at, config = rows[fired]
    assert closed_at is not None
    assert closed_at.isoformat().startswith("2026-06-01T10:07")
    assert "allowChange" not in config
    assert rows[no_audit][0] is None
    assert rows[running][0] is None
    assert "allowChange" not in rows[tie][1]
    assert "1 vote(s) backfilled" in report
    assert "removed allowChange from the config of 2 vote(s)" in report
    assert str(tie) in report and "'tie'" in report

    command.downgrade(alembic_cfg, "1a9feecb23a5")
    with engine.connect() as conn:
        cols = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'vote' AND column_name = 'closed_at'"
            )
        ).all()
    assert cols == []
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def _agenda_fk_rule(conn) -> str:
    """Return `confdeltype` of the foreign key on `vote.agenda_item_id` (c, n, ...)."""
    return conn.execute(
        text(
            "SELECT con.confdeltype FROM pg_constraint AS con "
            "JOIN pg_attribute AS att ON att.attrelid = con.conrelid "
            "AND att.attnum = ANY (con.conkey) "
            "WHERE con.conrelid = 'vote'::regclass AND con.contype = 'f' "
            "AND att.attname = 'agenda_item_id'"
        )
    ).scalar_one()


def test_meeting_started_at_and_vote_agenda_fk(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration eff772f93d8e adds `meeting.started_at` and keeps agenda votes.

    The upgrade adds the column without a backfill and logs the live and closed
    meetings that stay NULL. It changes the foreign key `vote.agenda_item_id` from
    CASCADE to SET NULL, so a meeting delete keeps the votes and their ballots. The
    downgrade restores CASCADE and drops the column.
    """
    _down(alembic_cfg, engine, "863a6833fea5")
    with engine.begin() as conn:
        assert _agenda_fk_rule(conn) == "c"
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-started-{uuid.uuid4()}"},
        ).scalar_one()
        meetings = [
            conn.execute(
                text(
                    "INSERT INTO meeting (gremium_id, title, status) "
                    "VALUES (:g, 'M', :s) RETURNING id"
                ),
                {"g": gremium, "s": status},
            ).scalar_one()
            for status in ("planned", "live", "closed")
        ]

    capfd.readouterr()
    command.upgrade(alembic_cfg, "eff772f93d8e")
    report = capfd.readouterr().err
    assert "2 live or closed meeting(s) without a known start stay NULL" in report

    closed = meetings[2]
    with engine.begin() as conn:
        assert _agenda_fk_rule(conn) == "n"
        assert (
            conn.execute(text("SELECT count(*) FROM meeting WHERE started_at IS NULL")).scalar_one()
            == 3
        )
        item = conn.execute(
            text(
                "INSERT INTO meeting_agenda_item (meeting_id, title) "
                "VALUES (:m, 'TOP') RETURNING id"
            ),
            {"m": closed},
        ).scalar_one()
        vote = conn.execute(
            text(
                "INSERT INTO vote (eligible_group, config, status, result, meeting_id, "
                "agenda_item_id) VALUES (:g, CAST(:c AS jsonb), 'closed', 'passed', "
                ":m, :i) RETURNING id"
            ),
            {
                "g": str(gremium),
                "c": '{"options": ["yes", "no"], "majorityRule": "simple"}',
                "m": closed,
                "i": item,
            },
        ).scalar_one()
        conn.execute(
            text("INSERT INTO ballot (vote_id, voter_sub, choice) VALUES (:v, 's', 'yes')"),
            {"v": vote},
        )
        conn.execute(text("DELETE FROM meeting WHERE id = :m"), {"m": closed})
        kept = conn.execute(
            text("SELECT meeting_id, agenda_item_id FROM vote WHERE id = :v"), {"v": vote}
        ).one()
        ballots = conn.execute(
            text("SELECT count(*) FROM ballot WHERE vote_id = :v"), {"v": vote}
        ).scalar_one()
    assert tuple(kept) == (None, None)
    assert ballots == 1

    command.downgrade(alembic_cfg, "863a6833fea5")
    with engine.connect() as conn:
        assert _agenda_fk_rule(conn) == "c"
        cols = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'meeting' AND column_name = 'started_at'"
            )
        ).all()
    assert cols == []
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


_SEED_MAGIC_LINK_BODY = {
    "de": (
        "Hallo,\n\nüber diesen Link gelangen Sie zu Ihrem Antrag:\n{{ link }}\n\n"
        "Der Link ist zeitlich begrenzt gültig. Wenn Sie das nicht angefordert "
        "haben, ignorieren Sie diese Mail.\n"
    ),
    "en": (
        "Hello,\n\nuse this link to access your application:\n{{ link }}\n\n"
        "The link is valid for a limited time. If you did not request it, "
        "ignore this email.\n"
    ),
}


def test_guest_application_settings_and_unlimited_links(
    alembic_cfg: Config, engine: Engine
) -> None:
    """Migration d5569d5542c6.

    The upgrade creates the settings row (12 hours, no link expiry), makes
    `magic_link.expires_at` nullable and allows NULL only for an edit link. The
    existing links keep their expiry. The downgrade gives a link without an expiry
    seven days, restores NOT NULL and drops the table.

    Another template with the seed text of the magic-link mail stays as it is. The test
    leaves the schema at head, because the teardown truncates
    ``guest_application_settings``.
    """
    _down(alembic_cfg, engine, "eff772f93d8e")
    with engine.begin() as conn:
        assert (
            conn.execute(text("SELECT to_regclass('guest_application_settings')")).scalar_one()
            is None
        )
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id")
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                "VALUES (:t, :fv, :flv) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO magic_link (application_id, token_hash, scope, expires_at, "
                "single_use) VALUES (:a, '\\x01', 'view', "
                "'2026-06-01 10:00:00+00', true)"
            ),
            {"a": app_id},
        )
        conn.execute(
            text(
                "INSERT INTO mail_template (key, body_i18n) VALUES ('magic_link', "
                "CAST(:b AS jsonb)) ON CONFLICT (key) DO UPDATE SET body_i18n = "
                "EXCLUDED.body_i18n"
            ),
            {"b": json.dumps(_SEED_MAGIC_LINK_BODY)},
        )
        conn.execute(
            text(
                "INSERT INTO mail_template (key, body_i18n) VALUES ('mig_probe', "
                "CAST(:b AS jsonb)) ON CONFLICT (key) DO UPDATE SET body_i18n = "
                "EXCLUDED.body_i18n"
            ),
            {"b": json.dumps(_SEED_MAGIC_LINK_BODY)},
        )

    command.upgrade(alembic_cfg, "d5569d5542c6")
    with engine.begin() as conn:
        body = conn.execute(
            text("SELECT body_i18n FROM mail_template WHERE key = 'magic_link'")
        ).scalar_one()
        assert "zeitlich begrenzt" not in body["de"]
        assert "Bewahren Sie den Link vertraulich auf. Er öffnet Ihren Antrag." in body["de"]
        assert "limited time" not in body["en"]
        assert "Keep this link private. It opens your application." in body["en"]
        probe = conn.execute(
            text("SELECT body_i18n FROM mail_template WHERE key = 'mig_probe'")
        ).scalar_one()
        assert probe == _SEED_MAGIC_LINK_BODY
        row = conn.execute(
            text(
                "SELECT id, confirm_ttl_hours, link_ttl_days, updated_by "
                "FROM guest_application_settings"
            )
        ).one()
        assert tuple(row) == (1, 12, None, None)
        kept = conn.execute(text("SELECT expires_at FROM magic_link")).scalar_one()
        assert kept.isoformat().startswith("2026-06-01T10:00")
        conn.execute(
            text(
                "INSERT INTO magic_link (application_id, token_hash, scope, expires_at) "
                "VALUES (:a, '\\x02', 'edit', NULL)"
            ),
            {"a": app_id},
        )
    for bad in (
        "INSERT INTO magic_link (application_id, token_hash, scope, expires_at) "
        "VALUES (:a, '\\x03', 'view', NULL)",
        "UPDATE guest_application_settings SET confirm_ttl_hours = 0",
        "UPDATE guest_application_settings SET confirm_ttl_hours = 721",
        "UPDATE guest_application_settings SET link_ttl_days = 0",
        "INSERT INTO guest_application_settings (id) VALUES (2)",
    ):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(text(bad), {"a": app_id})

    command.downgrade(alembic_cfg, "eff772f93d8e")
    with engine.begin() as conn:
        assert (
            conn.execute(text("SELECT to_regclass('guest_application_settings')")).scalar_one()
            is None
        )
        nullable = conn.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'magic_link' AND column_name = 'expires_at'"
            )
        ).scalar_one()
        assert nullable == "NO"
        week = conn.execute(
            text(
                "SELECT bool_and(expires_at > now() + interval '6 days') "
                "FROM magic_link WHERE token_hash = '\\x02'"
            )
        ).scalar_one()
        assert week is True
        conn.execute(text("DELETE FROM magic_link"))
        body = conn.execute(
            text("SELECT body_i18n FROM mail_template WHERE key = 'magic_link'")
        ).scalar_one()
        assert body == _SEED_MAGIC_LINK_BODY
        conn.execute(text("DELETE FROM mail_template WHERE key = 'mig_probe'"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def _self_status_check(conn) -> tuple[str, bool] | None:
    """Return the definition and `convalidated` of the self-status check, or None."""
    row = conn.execute(
        text(
            "SELECT pg_get_constraintdef(oid), convalidated FROM pg_constraint "
            "WHERE conrelid = 'meeting_attendance'::regclass "
            "AND conname = 'ck_meeting_attendance_self_status'"
        )
    ).one_or_none()
    return None if row is None else (row[0], row[1])


def test_attendance_self_status_check_not_valid(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration 96421ecdbc54 adds the self-status check as NOT VALID.

    An older (self, absent) row survives the upgrade, and the upgrade logs it. A new
    such row fails. A change of the older row must set an allowed status. The
    downgrade drops the check.
    """
    _down(alembic_cfg, engine, "d5569d5542c6")
    with engine.begin() as conn:
        assert _self_status_check(conn) is None
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-att-{uuid.uuid4()}"},
        ).scalar_one()
        meeting = conn.execute(
            text(
                "INSERT INTO meeting (gremium_id, title, status) "
                "VALUES (:g, 'M', 'closed') RETURNING id"
            ),
            {"g": gremium},
        ).scalar_one()
        people = [
            conn.execute(
                text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
                {"s": f"att-{n}-{uuid.uuid4()}"},
            ).scalar_one()
            for n in range(2)
        ]
        legacy = conn.execute(
            text(
                "INSERT INTO meeting_attendance (meeting_id, principal_id, status, source) "
                "VALUES (:m, :p, 'absent', 'self') RETURNING id"
            ),
            {"m": meeting, "p": people[0]},
        ).scalar_one()

    capfd.readouterr()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    report = capfd.readouterr().err
    assert "1 older self-reported row(s) with status 'absent'" in report

    with engine.begin() as conn:
        check = _self_status_check(conn)
        assert check is not None
        assert check[1] is False
        assert "source <> 'self'" in check[0]
        status = conn.execute(
            text("SELECT status FROM meeting_attendance WHERE id = :i"), {"i": legacy}
        ).scalar_one()
        assert status == "absent"
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO meeting_attendance (meeting_id, principal_id, status, source) "
                "VALUES (:m, :p, 'absent', 'self')"
            ),
            {"m": meeting, "p": people[1]},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text("UPDATE meeting_attendance SET note = 'x' WHERE id = :i"), {"i": legacy})
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO meeting_attendance (meeting_id, principal_id, status, source) "
                "VALUES (:m, :p, 'absent', 'lead')"
            ),
            {"m": meeting, "p": people[1]},
        )
        conn.execute(
            text("UPDATE meeting_attendance SET status = 'excused' WHERE id = :i"),
            {"i": legacy},
        )

    command.downgrade(alembic_cfg, "d5569d5542c6")
    with engine.connect() as conn:
        assert _self_status_check(conn) is None
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def _has_table(conn, name: str) -> bool:
    return conn.execute(text("SELECT to_regclass(:n)"), {"n": name}).scalar_one() is not None


def _attachment_columns(conn) -> dict[str, str]:
    return dict(
        conn.execute(
            text(
                "SELECT column_name, is_nullable FROM information_schema.columns "
                "WHERE table_name = 'attachment'"
            )
        ).all()
    )


def test_attachment_drafts(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 1ee8a0d3928c.

    The upgrade makes `attachment.application_id` nullable, adds the two draft
    columns, both checks, the two partial indexes and the `attachment_draft_token`
    table. An existing row stays. The downgrade drops the token table, deletes the
    drafts, restores NOT NULL and drops the columns.
    """
    _down(alembic_cfg, engine, "96421ecdbc54")
    with engine.begin() as conn:
        cols = _attachment_columns(conn)
        assert cols["application_id"] == "NO"
        assert "draft_token_hash" not in cols
        assert not _has_table(conn, "attachment_draft_token")
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id")
        ).scalar_one()
        app_id = conn.execute(
            text(
                "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                "VALUES (:t, :fv, :flv) RETURNING id"
            ),
            {"t": type_id, "fv": fv, "flv": flv},
        ).scalar_one()
        bound = conn.execute(
            text(
                "INSERT INTO attachment (application_id, filename, mime, size) "
                "VALUES (:a, 'b.pdf', 'application/pdf', 1) RETURNING id"
            ),
            {"a": app_id},
        ).scalar_one()

    command.upgrade(alembic_cfg, "1ee8a0d3928c")
    with engine.begin() as conn:
        cols = _attachment_columns(conn)
        assert cols["application_id"] == "YES"
        assert cols["draft_token_hash"] == "YES"
        assert cols["draft_expires_at"] == "YES"
        indexes = set(
            conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'attachment'")
            ).scalars()
        )
        assert {"ix_attachment_draft_expires_at", "ix_attachment_draft_token_hash"} <= indexes
        assert (
            conn.execute(
                text("SELECT application_id FROM attachment WHERE id = :i"), {"i": bound}
            ).scalar_one()
            == app_id
        )
        conn.execute(
            text(
                "INSERT INTO attachment (filename, mime, size, draft_token_hash, "
                "draft_expires_at) VALUES ('d.pdf', 'application/pdf', 1, '\\x01', "
                "now() + interval '7 days')"
            )
        )
        assert _has_table(conn, "attachment_draft_token")
        conn.execute(
            text(
                "INSERT INTO attachment_draft_token (token_hash, expires_at) "
                "VALUES ('\\x01', now() + interval '7 days')"
            )
        )
        token_indexes = set(
            conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'attachment_draft_token'")
            ).scalars()
        )
        assert {
            "pk_attachment_draft_token",
            "ix_attachment_draft_token_expires_at",
        } <= token_indexes
    for bad in (
        "INSERT INTO attachment (filename, mime, size) VALUES ('x', 'a/b', 1)",
        "INSERT INTO attachment (application_id, filename, mime, size, "
        "draft_token_hash, draft_expires_at) VALUES (:a, 'x', 'a/b', 1, '\\x01', now())",
        "INSERT INTO attachment (filename, mime, size, draft_token_hash) "
        "VALUES ('x', 'a/b', 1, '\\x01')",
        "INSERT INTO attachment (application_id, filename, mime, size, "
        "draft_expires_at) VALUES (:a, 'x', 'a/b', 1, now())",
    ):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(text(bad), {"a": app_id})

    command.downgrade(alembic_cfg, "96421ecdbc54")
    with engine.begin() as conn:
        cols = _attachment_columns(conn)
        assert cols["application_id"] == "NO"
        assert "draft_token_hash" not in cols
        assert "draft_expires_at" not in cols
        assert not _has_table(conn, "attachment_draft_token")
        ids = list(conn.execute(text("SELECT id FROM attachment")).scalars())
        assert ids == [bound]
        conn.execute(text("DELETE FROM attachment"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_protocol_keeper_period_backfill(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration 734556b61a72 adds the keeper periods and backfills them.

    A live or closed meeting with a protokollant gets one period. The start is the
    real start, else the planned start in Europe/Berlin, else the creation time. A
    closed meeting ends at `closed_at`, never before the start: a close before the
    planned start keeps the check. A planned meeting and a meeting without a
    protokollant get no period. The downgrade drops the table.
    """
    _down(alembic_cfg, engine, "1ee8a0d3928c")
    with engine.begin() as conn:
        assert conn.execute(text("SELECT to_regclass('protocol_keeper_period')")).scalar() is None
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-keeper-{uuid.uuid4()}"},
        ).scalar_one()
        keeper = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"keeper-{uuid.uuid4()}"},
        ).scalar_one()

        def meeting(status: str, **cols: object) -> uuid.UUID:
            values = {"gremium_id": gremium, "title": "M", "status": status}
            values["protokollant_id"] = cols.pop("protokollant_id", keeper)
            values.update(cols)
            names = list(values)
            placeholders = ", ".join(f":{n}" for n in names)
            return conn.execute(
                text(
                    f"INSERT INTO meeting ({', '.join(names)}) VALUES ({placeholders}) RETURNING id"
                ),
                values,
            ).scalar_one()

        live = meeting("live", started_at="2026-06-20T16:05:00+00:00")
        early = meeting(
            "closed", date="2026-06-20", start_time="18:00", closed_at="2026-06-20T15:30:00+00:00"
        )
        closed = meeting(
            "closed",
            date="2026-06-20",
            start_time="18:00",
            closed_at="2026-06-20T19:00:00+00:00",
        )
        undated = meeting("closed")
        planned = meeting("planned", date="2026-06-20", start_time="18:00")
        nobody = meeting("closed", protokollant_id=None)

    capfd.readouterr()
    command.upgrade(alembic_cfg, "734556b61a72")
    assert "4 period(s) backfilled" in capfd.readouterr().err

    with engine.begin() as conn:
        rows = {
            r.meeting_id: r
            for r in conn.execute(
                text(
                    "SELECT meeting_id, principal_id, from_at, to_at, handed_over_by, "
                    "from_agenda_item_id FROM protocol_keeper_period"
                )
            )
        }
        created = conn.execute(
            text("SELECT created_at FROM meeting WHERE id = :m"), {"m": undated}
        ).scalar_one()
    assert set(rows) >= {live, early, closed, undated}
    assert planned not in rows and nobody not in rows
    assert rows[live].from_at.isoformat() == "2026-06-20T16:05:00+00:00"
    assert rows[live].to_at is None
    assert rows[early].from_at.isoformat() == "2026-06-20T16:00:00+00:00"
    assert rows[early].to_at == rows[early].from_at
    assert rows[closed].to_at.isoformat() == "2026-06-20T19:00:00+00:00"
    assert rows[undated].from_at == created == rows[undated].to_at
    assert {r.handed_over_by for r in rows.values()} == {"system:migration"}
    assert {r.principal_id for r in rows.values()} == {keeper}
    assert all(r.from_agenda_item_id is None for r in rows.values())

    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO protocol_keeper_period (meeting_id, principal_id, from_at, "
                "handed_over_by) VALUES (:m, :p, now(), 'x')"
            ),
            {"m": live, "p": keeper},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO protocol_keeper_period (meeting_id, principal_id, to_at, "
                "handed_over_by) VALUES (:m, :p, now(), 'x')"
            ),
            {"m": live, "p": keeper},
        )
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO protocol_keeper_period (meeting_id, principal_id, "
                "handed_over_by) VALUES (:m, :p, 'x')"
            ),
            {"m": live, "p": keeper},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO protocol_keeper_period (meeting_id, principal_id, "
                "handed_over_by) VALUES (:m, :p, 'x')"
            ),
            {"m": live, "p": keeper},
        )

    command.downgrade(alembic_cfg, "1ee8a0d3928c")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('protocol_keeper_period')")).scalar() is None
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_substitute_groups(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 92f23ad77fc5 adds the faculty substitute groups.

    The upgrade creates both tables with the composite foreign key, the CHECK on
    `kind` and the partial unique index for members. The existing pool entries
    stay. The downgrade drops both tables. A second upgrade runs clean.
    `e12bd65b2a79` drops the tables again, so the checks run at `92f23ad77fc5`.
    """
    _down(alembic_cfg, engine, "734556b61a72")
    with engine.begin() as conn:
        assert conn.execute(text("SELECT to_regclass('substitute_group')")).scalar() is None
        assert conn.execute(text("SELECT to_regclass('substitute_group_member')")).scalar() is None
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-sg-{uuid.uuid4()}"},
        ).scalar_one()
        other = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('H', :s) RETURNING id"),
            {"s": f"g-sg-{uuid.uuid4()}"},
        ).scalar_one()
        person = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"sg-{uuid.uuid4()}"},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO delegation_substitute (gremium_id, substitute_principal_id) "
                "VALUES (:g, :p)"
            ),
            {"g": gremium, "p": person},
        )

    command.upgrade(alembic_cfg, "92f23ad77fc5")
    with engine.begin() as conn:
        names = set(
            conn.execute(
                text(
                    "SELECT conname FROM pg_constraint WHERE conrelid IN "
                    "('substitute_group'::regclass, 'substitute_group_member'::regclass)"
                )
            ).scalars()
        )
        assert {
            "uq_substitute_group_id_gremium",
            "pk_substitute_group_member",
            "fk_substitute_group_member_group",
            "ck_substitute_group_member_kind",
        } <= names
        assert (
            conn.execute(
                text("SELECT to_regclass('uq_substitute_group_member_gremium_member')")
            ).scalar()
            is not None
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM delegation_substitute WHERE gremium_id = :g"),
                {"g": gremium},
            ).scalar_one()
            == 1
        )
        group = conn.execute(
            text(
                "INSERT INTO substitute_group (gremium_id, name_i18n) "
                'VALUES (:g, \'{"de": "Info"}\') RETURNING id'
            ),
            {"g": gremium},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO substitute_group_member (group_id, principal_id, gremium_id, kind) "
                "VALUES (:grp, :p, :g, 'member')"
            ),
            {"grp": group, "p": person, "g": gremium},
        )

    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO substitute_group_member (group_id, principal_id, gremium_id, kind) "
                "VALUES (:grp, :p, :g, 'substitute')"
            ),
            {"grp": group, "p": person, "g": other},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text("UPDATE substitute_group_member SET kind = 'lead' WHERE group_id = :grp"),
            {"grp": group},
        )
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM substitute_group WHERE id = :grp"), {"grp": group})
        assert (
            conn.execute(
                text("SELECT count(*) FROM substitute_group_member WHERE group_id = :grp"),
                {"grp": group},
            ).scalar_one()
            == 0
        )

    command.downgrade(alembic_cfg, "734556b61a72")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('substitute_group')")).scalar() is None
    command.upgrade(alembic_cfg, "92f23ad77fc5")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('substitute_group')")).scalar() is not None
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_drop_substitute_groups(alembic_cfg: Config, engine: Engine) -> None:
    """Migration e12bd65b2a79 drops the faculty substitute groups.

    The upgrade drops both tables with their rows. The pool entries stay. The
    downgrade is lossy: it creates both tables again, empty, with the composite
    foreign key and the CHECK on `kind`. A second upgrade runs clean.
    """

    def tables(conn: Connection) -> set[str]:
        return {
            name
            for name in ("substitute_group", "substitute_group_member")
            if conn.execute(text("SELECT to_regclass(:t)"), {"t": name}).scalar() is not None
        }

    _down(alembic_cfg, engine, "4c2570138998")
    with engine.begin() as conn:
        assert tables(conn) == {"substitute_group", "substitute_group_member"}
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', :s) RETURNING id"),
            {"s": f"g-dsg-{uuid.uuid4()}"},
        ).scalar_one()
        person = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"dsg-{uuid.uuid4()}"},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO delegation_substitute (gremium_id, substitute_principal_id) "
                "VALUES (:g, :p)"
            ),
            {"g": gremium, "p": person},
        )
        group = conn.execute(
            text(
                "INSERT INTO substitute_group (gremium_id, name_i18n) "
                'VALUES (:g, \'{"de": "Info"}\') RETURNING id'
            ),
            {"g": gremium},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO substitute_group_member (group_id, principal_id, gremium_id, kind) "
                "VALUES (:grp, :p, :g, 'member')"
            ),
            {"grp": group, "p": person, "g": gremium},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert tables(conn) == set()
        assert (
            conn.execute(
                text("SELECT count(*) FROM delegation_substitute WHERE gremium_id = :g"),
                {"g": gremium},
            ).scalar_one()
            == 1
        )

    command.downgrade(alembic_cfg, "4c2570138998")
    with engine.begin() as conn:
        assert tables(conn) == {"substitute_group", "substitute_group_member"}
        assert conn.execute(text("SELECT count(*) FROM substitute_group")).scalar_one() == 0
        names = set(
            conn.execute(
                text(
                    "SELECT conname FROM pg_constraint WHERE conrelid IN "
                    "('substitute_group'::regclass, 'substitute_group_member'::regclass)"
                )
            ).scalars()
        )
        assert {
            "uq_substitute_group_id_gremium",
            "pk_substitute_group_member",
            "fk_substitute_group_member_group",
            "ck_substitute_group_member_kind",
        } <= names
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        assert tables(conn) == set()


def test_audit_verification_and_role_key_report(
    alembic_cfg: Config, engine: Engine, capfd: pytest.CaptureFixture[str]
) -> None:
    """Migration 373c9fe9cafb.

    The upgrade adds `audit_verification` with its CHECKs and the index on
    `started_at DESC`. It logs every role key that breaks `^[a-z][a-z0-9_]*$` and
    changes none. The downgrade drops the table.
    """
    _down(alembic_cfg, engine, "92f23ad77fc5")
    suffix = uuid.uuid4().hex[:6]
    with engine.begin() as conn:
        assert not _has_table(conn, "audit_verification")
        role = conn.execute(
            text("INSERT INTO role (key) VALUES (:k) RETURNING id"), {"k": f"Kasse-{suffix}"}
        ).scalar_one()
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES (:n, :s) RETURNING id"),
            {"n": f"Gremium {suffix}", "s": f"g-a10-{suffix}"},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO gremium_role (gremium_id, key) VALUES (:g, :k)"),
            {"g": gremium, "k": f"Schrift Fuehrung {suffix}"},
        )
        conn.execute(
            text("INSERT INTO gremium_role (gremium_id, key) VALUES (:g, :k)"),
            {"g": gremium, "k": f"ok_{suffix}"},
        )

    capfd.readouterr()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    err = capfd.readouterr().err
    assert f"role 'Kasse-{suffix}'" in err
    assert f"gremium role 'Schrift Fuehrung {suffix}' in gremium 'Gremium {suffix}'" in err
    assert f"ok_{suffix}" not in err

    with engine.begin() as conn:
        assert _has_table(conn, "audit_verification")
        assert (
            conn.execute(text("SELECT key FROM role WHERE id = :i"), {"i": role}).scalar_one()
            == f"Kasse-{suffix}"
        )
        index = conn.execute(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE indexname = 'ix_audit_verification_started_at'"
            )
        ).scalar_one()
        assert "started_at DESC" in index
        checks = set(
            conn.execute(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'audit_verification'::regclass AND contype = 'c'"
                )
            ).scalars()
        )
        assert checks == {
            "ck_audit_verification_trigger",
            "ck_audit_verification_reason",
            "ck_audit_verification_valid_reason",
        }
        conn.execute(
            text(
                "INSERT INTO audit_verification (started_at, valid, checked, trigger) "
                "VALUES (now(), true, 0, 'cron')"
            )
        )

    command.downgrade(alembic_cfg, "92f23ad77fc5")
    with engine.begin() as conn:
        assert not _has_table(conn, "audit_verification")
        conn.execute(text("DELETE FROM gremium_role WHERE gremium_id = :g"), {"g": gremium})
        conn.execute(text("DELETE FROM gremium WHERE id = :g"), {"g": gremium})
        conn.execute(text("DELETE FROM role WHERE id = :i"), {"i": role})
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_public_meeting_guests(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 4c2570138998: the meeting columns, `meeting_guest`, vote counts.

    The downgrade drops them; the upgrade is idempotent on a schema that has them.
    """
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(alembic_cfg)
    before = script.get_revision("4c2570138998").down_revision
    assert isinstance(before, str)
    command.downgrade(alembic_cfg, before)
    with engine.begin() as conn:
        assert not _has_table(conn, "meeting_guest")
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert _has_table(conn, "meeting_guest")
        cols = set(
            conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'meeting' AND column_name IN "
                    "('public_join','guests_mode','join_code')"
                )
            ).scalars()
        )
        assert cols == {"public_join", "guests_mode", "join_code"}
        checks = set(
            conn.execute(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'meeting_guest'::regclass AND contype = 'c'"
                )
            ).scalars()
        )
        assert checks == {"ck_meeting_guest_status"}
        assert (
            conn.execute(
                text(
                    "SELECT count(*) FROM pg_indexes WHERE indexname = 'uq_meeting_join_code_open'"
                )
            ).scalar_one()
            == 1
        )


def test_todo_link_budget_vote_gremium(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 527854b79d68.

    The upgrade adds ``vote_id``, ``gremium_id``, ``invoice_id`` and ``expense_id`` with
    their indexes and widens ``ck_todo_link_one_target``. The downgrade deletes the links
    of the new kinds, drops the columns and keeps the other links.

    A second run of the upgrade on the new schema changes nothing. The test runs below
    ``c4d1e2f3a5b6``, which replaces ``todo_link`` with ``link``.
    """
    new = ("vote_id", "gremium_id", "invoice_id", "expense_id")
    _down(alembic_cfg, engine, _BEFORE_LINK)

    def columns(conn: Connection) -> set[str]:
        return set(
            conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'todo_link'"
                )
            ).scalars()
        )

    with engine.begin() as conn:
        assert set(new) <= columns(conn)
        indexes = set(
            conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'todo_link'")
            ).scalars()
        )
        assert {f"{p}_todo_link_{c}" for c in new for p in ("uq", "ix")} <= indexes
        check = conn.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conname = 'ck_todo_link_one_target'"
            )
        ).scalar_one()
        assert "expense_id" in check and "vote_id" in check

    command.downgrade(alembic_cfg, "066ff25554e2")
    with engine.begin() as conn:
        assert not set(new) & columns(conn)
    command.upgrade(alembic_cfg, _BEFORE_LINK)
    command.downgrade(alembic_cfg, "066ff25554e2")
    command.upgrade(alembic_cfg, _BEFORE_LINK)
    with engine.begin() as conn:
        assert set(new) <= columns(conn)
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('M', :s) RETURNING id"),
            {"s": "mig-" + uuid.uuid4().hex[:8]},
        ).scalar_one()
        who = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": "mig-" + uuid.uuid4().hex[:8]},
        ).scalar_one()
        board = conn.execute(
            text(
                "INSERT INTO todo_board (name, kind, gremium_id) VALUES ('M', 'gremium', :g) "
                "RETURNING id"
            ),
            {"g": gremium},
        ).scalar_one()
        col = conn.execute(
            text(
                "INSERT INTO todo_column (board_id, name, position, is_done) "
                "VALUES (:b, 'Offen', 0, true) RETURNING id"
            ),
            {"b": board},
        ).scalar_one()
        card = conn.execute(
            text(
                "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
                "VALUES (:b, :c, 'K', 'm', :w) RETURNING id"
            ),
            {"b": board, "c": col, "w": who},
        ).scalar_one()
        other = conn.execute(
            text(
                "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
                "VALUES (:b, :c, 'L', 'n', :w) RETURNING id"
            ),
            {"b": board, "c": col, "w": who},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO todo_link (card_id, gremium_id, created_by) VALUES (:c, :g, :w)"),
            {"c": card, "g": gremium, "w": who},
        )
        conn.execute(
            text("INSERT INTO todo_link (card_id, todo_id, created_by) VALUES (:c, :t, :w)"),
            {"c": card, "t": other, "w": who},
        )
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO todo_link (card_id, gremium_id, todo_id, created_by) "
                "VALUES (:c, :g, :t, :w)"
            ),
            {"c": card, "g": gremium, "t": other, "w": who},
        )

    command.downgrade(alembic_cfg, "066ff25554e2")
    with engine.begin() as conn:
        kinds = conn.execute(text("SELECT todo_id FROM todo_link WHERE card_id = :c"), {"c": card})
        assert list(kinds.scalars()) == [other]
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM team WHERE id = :g"), {"g": gremium})
        conn.execute(text("DELETE FROM principal WHERE id = :w"), {"w": who})


_BEFORE_LINK = "a4c71e2b9d05"


def _card_world(conn: Connection) -> dict[str, uuid.UUID]:
    """A Team, a person, a board with one column and two cards."""
    tag = "mig-" + uuid.uuid4().hex[:8]
    ids: dict[str, uuid.UUID] = {}
    ids["gremium"] = conn.execute(
        text("INSERT INTO gremium (name, slug) VALUES ('M', :s) RETURNING id"), {"s": tag}
    ).scalar_one()
    ids["who"] = conn.execute(
        text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"), {"s": tag}
    ).scalar_one()
    ids["board"] = conn.execute(
        text(
            "INSERT INTO todo_board (name, kind, gremium_id) VALUES ('M', 'gremium', :g) "
            "RETURNING id"
        ),
        {"g": ids["gremium"]},
    ).scalar_one()
    column = conn.execute(
        text(
            "INSERT INTO todo_column (board_id, name, position, is_done) "
            "VALUES (:b, 'Offen', 0, true) RETURNING id"
        ),
        {"b": ids["board"]},
    ).scalar_one()
    for name, rank in (("card", "m"), ("other", "n")):
        ids[name] = conn.execute(
            text(
                "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
                "VALUES (:b, :c, 'K', :r, :w) RETURNING id"
            ),
            {"b": ids["board"], "c": column, "r": rank, "w": ids["who"]},
        ).scalar_one()
    return ids


def _ordered(one: tuple[str, uuid.UUID], other: tuple[str, uuid.UUID]) -> tuple[Any, ...]:
    def key(end: tuple[str, uuid.UUID]) -> tuple[bytes, bytes]:
        return end[0].encode(), end[1].bytes

    first, second = sorted((one, other), key=key)
    return (*first, *second)


def test_link_any_to_any(alembic_cfg: Config, engine: Engine) -> None:
    """Migration c4d1e2f3a5b6 (spec 001402, 001403).

    The upgrade moves each row of ``todo_link`` into ``link`` with the ends in the stored
    order, makes one link of two rows that link the same two cards (the older row
    wins) and drops ``todo_link``. A deleted element takes its links with it. The
    downgrade gives back the rows with a card end, one row for two cards.
    """
    _down(alembic_cfg, engine, _BEFORE_LINK)
    with engine.begin() as conn:
        ids = _card_world(conn)
        card, other, gremium, who = ids["card"], ids["other"], ids["gremium"], ids["who"]
        conn.execute(
            text(
                "INSERT INTO todo_link (card_id, gremium_id, created_by, created_at) "
                "VALUES (:c, :g, :w, now())"
            ),
            {"c": card, "g": gremium, "w": who},
        )
        older = conn.execute(
            text(
                "INSERT INTO todo_link (card_id, todo_id, created_by, created_at) "
                "VALUES (:c, :t, :w, now() - interval '1 day') RETURNING id"
            ),
            {"c": other, "t": card, "w": who},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO todo_link (card_id, todo_id, created_by, created_at) "
                "VALUES (:c, :t, :w, now())"
            ),
            {"c": card, "t": other, "w": who},
        )
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert conn.execute(text("SELECT to_regclass('public.todo_link')")).scalar() is None
        rows = conn.execute(
            text(
                "SELECT id, a_kind, a_id, b_kind, b_id FROM link "
                "WHERE a_id IN (:c, :o) OR b_id IN (:c, :o)"
            ),
            {"c": card, "o": other},
        ).all()
        ends = {tuple(row[1:]) for row in rows}
        assert ends == {
            _ordered(("todo", card), ("gremium", gremium)),
            _ordered(("todo", card), ("todo", other)),
        }
        assert older in {row[0] for row in rows}
        with pytest.raises(IntegrityError), conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) "
                    "VALUES ('todo', :c, 'todo', :c, :w)"
                ),
                {"c": card, "w": who},
            )
        conn.execute(text("DELETE FROM todo_card WHERE id = :o"), {"o": other})
        left = conn.execute(
            text("SELECT count(*) FROM link WHERE a_id = :c OR b_id = :c"), {"c": card}
        ).scalar_one()
        assert left == 1
        other = conn.execute(
            text(
                "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
                "SELECT board_id, column_id, 'L', 'o', created_by FROM todo_card "
                "WHERE id = :c RETURNING id"
            ),
            {"c": card},
        ).scalar_one()
        a, b = sorted((card, other), key=lambda u: u.bytes)
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) "
                "VALUES ('todo', :a, 'todo', :b, :w), ('gremium', :g, 'meeting', :m, :w)"
            ),
            {"a": a, "b": b, "g": gremium, "m": uuid.uuid4(), "w": who},
        )

    command.downgrade(alembic_cfg, _BEFORE_LINK)
    with engine.begin() as conn:
        assert conn.execute(text("SELECT to_regclass('public.link')")).scalar() is None
        rows = conn.execute(
            text(
                "SELECT card_id, gremium_id, todo_id FROM todo_link "
                "WHERE card_id IN (:c, :o) OR todo_id IN (:c, :o)"
            ),
            {"c": card, "o": other},
        ).all()
        assert sorted(rows, key=str) == sorted([(card, gremium, None), (a, None, b)], key=str)
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM team WHERE id = :g"), {"g": gremium})
        conn.execute(text("DELETE FROM principal WHERE id = :w"), {"w": who})


def _vote_status_checks(conn: Connection) -> dict[str, str]:
    """Return the status CHECKs of ``vote`` by name, with their condition."""
    rows = conn.execute(
        text(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'vote'::regclass AND contype = 'c' "
            "AND pg_get_constraintdef(oid) LIKE '%status%'"
        )
    )
    return {name: cond for name, cond in rows.tuples()}


def test_fix_vote_status_constraint(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 4fd514277924.

    A database that 0001 built before ``cancelled`` existed keeps the old
    ``ck_vote_vote_status`` beside the ``vote_status`` of 0012, and that old CHECK refuses
    every cancel. The upgrade leaves one CHECK under the convention name that allows
    ``cancelled``. A second run changes nothing.
    """
    _down(alembic_cfg, engine, "b80a146809d4")
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE vote DROP CONSTRAINT IF EXISTS ck_vote_vote_status"))
        conn.execute(
            text(
                "ALTER TABLE vote ADD CONSTRAINT ck_vote_vote_status "
                "CHECK (status IN ('draft','open','closed'))"
            )
        )
        vote = conn.execute(
            text(
                "INSERT INTO vote (eligible_group, config, status) "
                "VALUES ('stupa', '{}'::jsonb, 'open') RETURNING id"
            )
        ).scalar_one()
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text("UPDATE vote SET status = 'cancelled' WHERE id = :v"), {"v": vote})

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    command.downgrade(alembic_cfg, "b80a146809d4")
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        checks = _vote_status_checks(conn)
        assert list(checks) == ["ck_vote_vote_status"]
        assert "cancelled" in checks["ck_vote_vote_status"]
        conn.execute(text("UPDATE vote SET status = 'cancelled' WHERE id = :v"), {"v": vote})
        conn.execute(text("DELETE FROM vote WHERE id = :v"), {"v": vote})


def test_make_open_votes_secret(alembic_cfg: Config, engine: Engine) -> None:
    """Migration d8a799699d0f.

    An open motion and an open election lose their ``ballot`` rows: each voter gets a
    ``voted_marker`` and each choice a ``secret_ballot``, and ``secret`` becomes true.
    The counts stay the same. A motion without the key ``secret`` is open and converts.
    An election without the key is secret and stays. A poll and a secret motion stay as
    they are. A second run changes nothing.
    """
    _down(alembic_cfg, engine, "4fd514277924")
    with engine.begin() as conn:

        def _vote(kind: str, config: dict[str, object]) -> uuid.UUID:
            return conn.execute(
                text(
                    "INSERT INTO vote (eligible_group, config, status, kind) "
                    "VALUES ('g', CAST(:c AS jsonb), 'closed', :k) RETURNING id"
                ),
                {"c": json.dumps(config), "k": kind},
            ).scalar_one()

        def _ballot(vote: uuid.UUID, sub: str, choice: str) -> None:
            conn.execute(
                text("INSERT INTO ballot (vote_id, voter_sub, choice) VALUES (:v, :s, :c)"),
                {"v": vote, "s": sub, "c": choice},
            )

        motion = {"options": ["yes", "no", "abstain"], "majorityRule": "simple"}
        open_motion = _vote("motion", {**motion, "secret": False})
        keyless_motion = _vote("motion", motion)
        secret_motion = _vote("motion", {**motion, "secret": True})
        election = {"seats": 1, "candidates": [{"id": "c1", "name": "A"}]}
        open_election = _vote("election", {**election, "secret": False})
        keyless_election = _vote("election", election)
        poll = _vote("poll", {"mode": "single", "options": ["a", "b"], "secret": False})
        for sub, choice in (("u1", "yes"), ("u2", "yes"), ("u3", "no")):
            _ballot(open_motion, sub, choice)
        _ballot(keyless_motion, "u1", "abstain")
        _ballot(open_election, "u1", '["c1"]')
        _ballot(poll, "u1", "a")
        conn.execute(
            text("INSERT INTO voted_marker (vote_id, voter_sub) VALUES (:v, 'u1')"),
            {"v": secret_motion},
        )
        conn.execute(
            text("INSERT INTO secret_ballot (vote_id, choice) VALUES (:v, 'no')"),
            {"v": secret_motion},
        )

    command.upgrade(alembic_cfg, "d8a799699d0f")
    command.downgrade(alembic_cfg, "4fd514277924")
    command.upgrade(alembic_cfg, "d8a799699d0f")
    with engine.begin() as conn:

        def _rows(sql: str, vote: uuid.UUID) -> list[str]:
            return sorted(conn.execute(text(sql), {"v": vote}).scalars())

        def _secret(vote: uuid.UUID) -> object:
            return conn.execute(
                text("SELECT config->'secret' FROM vote WHERE id = :v"), {"v": vote}
            ).scalar_one()

        ballots = "SELECT voter_sub FROM ballot WHERE vote_id = :v"
        markers = "SELECT voter_sub FROM voted_marker WHERE vote_id = :v"
        choices = "SELECT choice FROM secret_ballot WHERE vote_id = :v"
        assert _rows(ballots, open_motion) == []
        assert _rows(markers, open_motion) == ["u1", "u2", "u3"]
        assert _rows(choices, open_motion) == ["no", "yes", "yes"]
        assert _secret(open_motion) is True
        assert _rows(markers, keyless_motion) == ["u1"]
        assert _rows(choices, keyless_motion) == ["abstain"]
        assert _secret(keyless_motion) is True
        assert _rows(markers, open_election) == ["u1"]
        assert _rows(choices, open_election) == ['["c1"]']
        assert _secret(open_election) is True
        assert _secret(keyless_election) is None
        assert _rows(markers, secret_motion) == ["u1"]
        assert _rows(choices, secret_motion) == ["no"]
        assert _rows(ballots, poll) == ["u1"]
        assert _rows(markers, poll) == []
        assert _secret(poll) is False
        for vote in (
            open_motion,
            keyless_motion,
            secret_motion,
            open_election,
            keyless_election,
            poll,
        ):
            conn.execute(text("DELETE FROM vote WHERE id = :v"), {"v": vote})
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_make_open_polls_secret(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 334e15ec6ff5.

    An open poll loses its ``ballot`` rows: each voter gets a ``voted_marker`` and each
    answer a ``secret_ballot``, and ``secret`` becomes true. A poll without the key
    ``secret`` is open and converts. A secret poll and an open motion stay as they are.
    A second run changes nothing.
    """
    _down(alembic_cfg, engine, "d8a799699d0f")
    with engine.begin() as conn:

        def _vote(kind: str, config: dict[str, object]) -> uuid.UUID:
            return conn.execute(
                text(
                    "INSERT INTO vote (eligible_group, config, status, kind) "
                    "VALUES ('g', CAST(:c AS jsonb), 'closed', :k) RETURNING id"
                ),
                {"c": json.dumps(config), "k": kind},
            ).scalar_one()

        def _ballot(vote: uuid.UUID, sub: str, choice: str) -> None:
            conn.execute(
                text("INSERT INTO ballot (vote_id, voter_sub, choice) VALUES (:v, :s, :c)"),
                {"v": vote, "s": sub, "c": choice},
            )

        poll = {"mode": "single", "options": ["a", "b"]}
        open_poll = _vote("poll", {**poll, "secret": False})
        keyless_poll = _vote("poll", poll)
        secret_poll = _vote("poll", {**poll, "secret": True})
        motion = _vote("motion", {"options": ["yes", "no"], "secret": False})
        for sub, choice in (("u1", '["a"]'), ("u2", '["a"]'), ("u3", '["b"]')):
            _ballot(open_poll, sub, choice)
        _ballot(keyless_poll, "u1", '["b"]')
        _ballot(motion, "u1", "yes")
        conn.execute(
            text("INSERT INTO voted_marker (vote_id, voter_sub) VALUES (:v, 'u1')"),
            {"v": secret_poll},
        )
        conn.execute(
            text("INSERT INTO secret_ballot (vote_id, choice) VALUES (:v, '[\"a\"]')"),
            {"v": secret_poll},
        )

    command.upgrade(alembic_cfg, "334e15ec6ff5")
    command.downgrade(alembic_cfg, "d8a799699d0f")
    command.upgrade(alembic_cfg, "334e15ec6ff5")
    with engine.begin() as conn:

        def _rows(sql: str, vote: uuid.UUID) -> list[str]:
            return sorted(conn.execute(text(sql), {"v": vote}).scalars())

        def _secret(vote: uuid.UUID) -> object:
            return conn.execute(
                text("SELECT config->'secret' FROM vote WHERE id = :v"), {"v": vote}
            ).scalar_one()

        ballots = "SELECT voter_sub FROM ballot WHERE vote_id = :v"
        markers = "SELECT voter_sub FROM voted_marker WHERE vote_id = :v"
        choices = "SELECT choice FROM secret_ballot WHERE vote_id = :v"
        assert _rows(ballots, open_poll) == []
        assert _rows(markers, open_poll) == ["u1", "u2", "u3"]
        assert _rows(choices, open_poll) == ['["a"]', '["a"]', '["b"]']
        assert _secret(open_poll) is True
        assert _rows(markers, keyless_poll) == ["u1"]
        assert _rows(choices, keyless_poll) == ['["b"]']
        assert _secret(keyless_poll) is True
        assert _rows(markers, secret_poll) == ["u1"]
        assert _rows(choices, secret_poll) == ['["a"]']
        assert _rows(ballots, motion) == ["u1"]
        assert _secret(motion) is False
        for vote in (open_poll, keyless_poll, secret_poll, motion):
            conn.execute(text("DELETE FROM vote WHERE id = :v"), {"v": vote})
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_drop_dead_columns(alembic_cfg: Config, engine: Engine) -> None:
    """Migration c71e5a0d9f42.

    The extra protocol recipients move from ``mail_list`` into the gremium. A draft hash
    without a token row gets one. A temporary role assignment, an ended membership and
    a view link go, the plain rows stay. A ``ballot`` row stops the upgrade.
    """
    _down(alembic_cfg, engine, "b6f901a77cb7")
    with engine.begin() as conn:
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', 'g-dead') RETURNING id")
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO mail_list (gremium_id, name, recipients, active) VALUES "
                "(:g, 'protocol', '{b@x,a@x}', true), (:g, 'off', '{z@x}', false)"
            ),
            {"g": gremium},
        )
        conn.execute(
            text(
                "INSERT INTO attachment (filename, mime, size, draft_token_hash, "
                "draft_expires_at) VALUES ('d', 'a/b', 1, '\\x0f', now() + interval '2 days')"
            )
        )
        principal = conn.execute(
            text("INSERT INTO principal (sub) VALUES ('dead-sub') RETURNING id")
        ).scalar_one()
        role = conn.execute(text("SELECT id FROM role WHERE key = 'member'")).scalar_one()
        conn.execute(
            text(
                "INSERT INTO role_assignment (principal_id, role_id, valid_until) VALUES "
                "(:p, :r, now() + interval '1 day'), (:p, :r, NULL)"
            ),
            {"p": principal, "r": role},
        )
        groles = conn.execute(
            text("INSERT INTO gremium_role (gremium_id, key) VALUES (:g, 'member') RETURNING id"),
            {"g": gremium},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO gremium_membership (principal_id, gremium_id, gremium_role_id, "
                "valid_until) VALUES (:p, :g, :r, now() - interval '1 day')"
            ),
            {"p": principal, "g": gremium, "r": groles},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert conn.execute(
            text("SELECT protocol_recipients FROM team_meeting_settings WHERE team_id = :g"),
            {"g": gremium},
        ).scalar_one() == ["b@x", "a@x"]
        assert conn.execute(text("SELECT to_regclass('mail_list')")).scalar_one() is None
        assert conn.execute(text("SELECT to_regclass('ballot')")).scalar_one() is None
        assert (
            conn.execute(
                text("SELECT count(*) FROM attachment_draft_token WHERE token_hash = '\\x0f'")
            ).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM role_assignment WHERE principal_id = :p"),
                {"p": principal},
            ).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM gremium_membership WHERE principal_id = :p"),
                {"p": principal},
            ).scalar_one()
            == 0
        )
        conn.execute(text("DELETE FROM attachment WHERE draft_token_hash = '\\x0f'"))
        conn.execute(text("DELETE FROM attachment_draft_token WHERE token_hash = '\\x0f'"))
        conn.execute(text("DELETE FROM role_assignment WHERE principal_id = :p"), {"p": principal})
        conn.execute(text("DELETE FROM principal WHERE id = :p"), {"p": principal})
        conn.execute(text("DELETE FROM team WHERE id = :g"), {"g": gremium})

    command.downgrade(alembic_cfg, "b6f901a77cb7")
    with engine.begin() as conn:
        vote = conn.execute(
            text(
                "INSERT INTO vote (eligible_group, config, status) "
                "VALUES ('g', '{}'::jsonb, 'closed') RETURNING id"
            )
        ).scalar_one()
        conn.execute(
            text("INSERT INTO ballot (vote_id, voter_sub, choice) VALUES (:v, 's', 'yes')"),
            {"v": vote},
        )
    with pytest.raises(Exception, match="ballot still holds rows"):
        command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM vote WHERE id = :v"), {"v": vote})
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def _plan_tree(conn: Connection, key: str) -> dict[str, object]:
    """Insert a budget with two Titel, a Kostenstelle and three years, before fea8282a392b."""

    def node(k: str, parent: object, side: str | None, *, plan: bool = False) -> object:
        return conn.execute(
            text(
                "INSERT INTO budget (key, path_key, name, parent_id, side, plan_enabled) "
                "VALUES (:k, :p, :k, :parent, :side, :plan) RETURNING id"
            ),
            {"k": k, "p": f"{key}-{k}", "parent": parent, "side": side, "plan": plan},
        ).scalar_one()

    def year(number: int, *, closed: bool = False) -> object:
        return conn.execute(
            text(
                "INSERT INTO fiscal_year (budget_id, year, start_date, end_date, closed_at) "
                "VALUES (:b, :y, make_date(:y, 1, 1), make_date(:y, 12, 31), "
                "CASE WHEN :closed THEN now() END) RETURNING id"
            ),
            {"b": top, "y": number, "closed": closed},
        ).scalar_one()

    top = node(key, None, None, plan=True)
    inc = node("1", top, "income")
    exp = node("8", top, "expense")
    leaf = node("81", exp, "expense")
    return {
        "top": top,
        "inc": inc,
        "exp": exp,
        "leaf": leaf,
        "made": year(2026),
        "bare": year(2027),
        "closed": year(2025, closed=True),
    }


def _plan_version(conn: Connection, fy: object, state: str, steps: str = "[]") -> object:
    plan = conn.execute(
        text("INSERT INTO budget_plan (fiscal_year_id) VALUES (:fy) RETURNING id"), {"fy": fy}
    ).scalar_one()
    return conn.execute(
        text(
            "INSERT INTO budget_plan_version (plan_id, number, state, steps, in_force_at) "
            "VALUES (:p, 0, :s, CAST(:steps AS jsonb), now()) RETURNING id"
        ),
        {"p": plan, "s": state, "steps": steps},
    ).scalar_one()


def test_the_side_moves_from_the_node_to_the_plan_line(alembic_cfg: Config, engine: Engine) -> None:
    """Migration fea8282a392b: the line of a Titel takes the side of its node.

    A line below a Titel holds no side of its own, the node loses the column, and the
    role ``admin`` gets the permission for the state by hand. The downgrade gives the
    node its side again.
    """
    _down(alembic_cfg, engine, "8d53b821d874")
    with engine.begin() as conn:
        t = _plan_tree(conn, "MIGA")
        version = _plan_version(conn, t["made"], "in_force", '[{"name": "Beschluss"}]')
        for node in ("inc", "exp", "leaf"):
            conn.execute(
                text(
                    "INSERT INTO budget_plan_line (version_id, budget_id, amount, name) "
                    "VALUES (:v, :b, 5, 'alt')"
                ),
                {"v": version, "b": t[node]},
            )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        sides = dict(
            conn.execute(
                text("SELECT budget_id, side FROM budget_plan_line WHERE version_id = :v"),
                {"v": version},
            ).all()
        )
        assert sides == {t["inc"]: "income", t["exp"]: "expense", t["leaf"]: None}
        assert (
            conn.execute(
                text("SELECT state FROM budget_plan_version WHERE id = :v"), {"v": version}
            ).scalar_one()
            == "in_force"
        )
        assert (
            conn.execute(
                text(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_name = 'budget' AND column_name = 'side'"
                )
            ).scalar_one()
            == 0
        )
        assert (
            conn.execute(
                text(
                    "SELECT count(*) FROM role_permission rp JOIN role r ON r.id = rp.role_id "
                    "WHERE rp.permission = 'budget.plan.set_state' AND r.key = 'admin'"
                )
            ).scalar_one()
            == 1
        )

    command.downgrade(alembic_cfg, "8d53b821d874")
    with engine.begin() as conn:
        assert dict(
            conn.execute(
                text("SELECT id, side FROM budget WHERE id IN (:a, :b)"),
                {"a": t["inc"], "b": t["exp"]},
            ).all()
        ) == {t["inc"]: "income", t["exp"]: "expense"}
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_a_plan_of_the_switch_goes_back_to_the_draft(alembic_cfg: Config, engine: Engine) -> None:
    """Migration fea8282a392b: a plan that only the switch made is a draft again.

    The allocations stay. An open year without a plan gets a draft from its
    allocations, where a parent holds the sum of its children. A closed year gets none.
    """
    _down(alembic_cfg, engine, "8d53b821d874")
    with engine.begin() as conn:
        t = _plan_tree(conn, "MIGB")
        made = _plan_version(conn, t["made"], "in_force")
        conn.execute(
            text(
                "INSERT INTO budget_plan_line (version_id, budget_id, amount, name, path_key) "
                "VALUES (:v, :b, 7, 'alt', 'ALT')"
            ),
            {"v": made, "b": t["leaf"]},
        )
        for fy in ("made", "bare", "closed"):
            conn.execute(
                text(
                    "INSERT INTO budget_allocation (budget_id, fiscal_year_id, allocated) "
                    "VALUES (:b, :fy, 7), (:e, :fy, 99)"
                ),
                {"b": t["leaf"], "e": t["exp"], "fy": t[fy]},
            )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert conn.execute(
            text("SELECT state, in_force_at FROM budget_plan_version WHERE id = :v"), {"v": made}
        ).one() == ("draft", None)
        assert conn.execute(
            text("SELECT name, path_key FROM budget_plan_line WHERE version_id = :v"), {"v": made}
        ).one() == (None, None)
        assert (
            conn.execute(
                text("SELECT count(*) FROM budget_allocation WHERE fiscal_year_id = :fy"),
                {"fy": t["made"]},
            ).scalar_one()
            == 2
        )
        drafted = conn.execute(
            text(
                "SELECT l.budget_id, l.amount, l.side, v.state, v.number "
                "FROM budget_plan p JOIN budget_plan_version v ON v.plan_id = p.id "
                "JOIN budget_plan_line l ON l.version_id = v.id WHERE p.fiscal_year_id = :fy"
            ),
            {"fy": t["bare"]},
        ).all()
        assert {row[0]: (row[1], row[2], row[3], row[4]) for row in drafted} == {
            t["inc"]: (0, None, "draft", 0),
            t["exp"]: (7, None, "draft", 0),
            t["leaf"]: (7, None, "draft", 0),
        }
        assert (
            conn.execute(
                text("SELECT count(*) FROM budget_plan WHERE fiscal_year_id = :fy"),
                {"fy": t["closed"]},
            ).scalar_one()
            == 0
        )


def _old_tree(conn: Connection, paths: tuple[str, ...]) -> dict[str, object]:
    """Insert cost centers by their path keys in the form before 9c1f5d3a7e42."""
    ids: dict[str, object] = {}
    for path in paths:
        parent, _, key = path.rpartition("-")
        ids[path] = conn.execute(
            text(
                "INSERT INTO budget (key, path_key, name, parent_id) "
                "VALUES (:k, :p, :k, :parent) RETURNING id"
            ),
            {"k": key, "p": path, "parent": ids.get(parent)},
        ).scalar_one()
    return ids


def test_path_keys_take_the_form_with_one_hyphen(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 9c1f5d3a7e42: the path key has one hyphen, the tree path keeps the tree.

    The line of a decided plan takes the new form too. The way back gives the path key
    with a hyphen per level again. Rule: (spec 000878).
    """
    _down(alembic_cfg, engine, "4b8e2f6c1a93")
    with engine.begin() as conn:
        ids = _old_tree(conn, ("MIGP", "MIGP-801", "MIGP-801-33"))
        fy = conn.execute(
            text(
                "INSERT INTO fiscal_year (budget_id, year, start_date, end_date) "
                "VALUES (:b, 2026, '2026-01-01', '2026-12-31') RETURNING id"
            ),
            {"b": ids["MIGP"]},
        ).scalar_one()
        version = _plan_version(conn, fy, "in_force")
        conn.execute(
            text(
                "INSERT INTO budget_plan_line (version_id, budget_id, amount, name, path_key) "
                "VALUES (:v, :b, 7, 'alt', 'MIGP-801-33')"
            ),
            {"v": version, "b": ids["MIGP-801-33"]},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        rows = conn.execute(
            text("SELECT tree_path, path_key FROM budget WHERE tree_path LIKE 'MIGP%'")
        ).all()
        assert {(row[0], row[1]) for row in rows} == {
            ("MIGP", "MIGP"),
            ("MIGP-801", "MIGP-801"),
            ("MIGP-801-33", "MIGP-80133"),
        }
        assert (
            conn.execute(
                text("SELECT path_key FROM budget_plan_line WHERE version_id = :v"), {"v": version}
            ).scalar_one()
            == "MIGP-80133"
        )

    command.downgrade(alembic_cfg, "4b8e2f6c1a93")
    with engine.begin() as conn:
        assert set(
            conn.execute(text("SELECT path_key FROM budget WHERE path_key LIKE 'MIGP%'")).scalars()
        ) == {"MIGP", "MIGP-801", "MIGP-801-33"}
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_two_cost_centres_with_one_path_key_stop_the_upgrade(
    alembic_cfg: Config, engine: Engine
) -> None:
    """Migration 9c1f5d3a7e42 names the cost centers that would share a path key.

    It changes no row before it stops. Rule: (spec 000878).
    """
    _down(alembic_cfg, engine, "4b8e2f6c1a93")
    with engine.begin() as conn:
        _old_tree(conn, ("MIGQ", "MIGQ-80", "MIGQ-80-133", "MIGQ-801", "MIGQ-801-33"))
    try:
        with pytest.raises(RuntimeError, match="MIGQ-80133 for MIGQ-80-133, MIGQ-801-33"):
            command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
        with engine.begin() as conn:
            assert (
                conn.execute(
                    text("SELECT count(*) FROM budget WHERE path_key = 'MIGQ-80-133'")
                ).scalar_one()
                == 1
            )
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM budget WHERE path_key LIKE 'MIGQ-80%-%'"))
            conn.execute(text("DELETE FROM budget WHERE path_key LIKE 'MIGQ%'"))
        command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_the_seeded_magic_link_subject_names_the_platform_by_the_branding(
    alembic_cfg: Config, engine: Engine
) -> None:
    """Migration 81852f245ccb: the seed subject becomes the builtin branded subject.

    A subject that an admin changed stays as it is. The way back restores the seed text.
    Rule: (spec 001231).
    """
    seed = {
        "de": "Ihr Zugangslink zur Antragsplattform",
        "en": "Your access link for the application platform",
    }
    _down(alembic_cfg, engine, "b7e2c4a91f03")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO mail_template (key, subject_i18n) VALUES ('magic_link', "
                "CAST(:s AS jsonb)) ON CONFLICT (key) DO UPDATE SET subject_i18n = "
                "EXCLUDED.subject_i18n"
            ),
            {"s": json.dumps({"de": seed["de"], "en": "Own subject"})},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        subject = conn.execute(
            text("SELECT subject_i18n FROM mail_template WHERE key = 'magic_link'")
        ).scalar_one()
        assert subject == {"de": "Ihr Zugangslink für {{ platformName }}", "en": "Own subject"}

    command.downgrade(alembic_cfg, "b7e2c4a91f03")
    with engine.begin() as conn:
        subject = conn.execute(
            text("SELECT subject_i18n FROM mail_template WHERE key = 'magic_link'")
        ).scalar_one()
        assert subject == {"de": seed["de"], "en": "Own subject"}
        conn.execute(text("DELETE FROM mail_template WHERE key = 'magic_link'"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_the_tickets_get_random_numbers(alembic_cfg: Config, engine: Engine) -> None:
    """Migration c7a94e12d5b3: each ticket gets eight random characters as its number.

    The status event of a duplicate names the new number of the first ticket. A number
    of the old form finds no ticket. The downgrade numbers the tickets by their creation.
    """
    _down(alembic_cfg, engine, "b4b30d8dba4d")
    first, second = uuid.uuid4(), uuid.uuid4()
    with engine.begin() as conn:
        for ticket_id, at in ((first, "2026-01-01"), (second, "2026-01-02")):
            conn.execute(
                text(
                    "INSERT INTO ticket (id, kind, title, body, reporter_email, created_at) "
                    "VALUES (:id, 'bug', 't', 'b', 'a@example.org', :at)"
                ),
                {"id": ticket_id, "at": at},
            )
        old = dict(conn.execute(text("SELECT id, number FROM ticket")).all())
        conn.execute(
            text(
                "INSERT INTO ticket_event (ticket_id, kind, payload) "
                "VALUES (:t, 'status', CAST(:p AS jsonb))"
            ),
            {"t": second, "p": json.dumps({"duplicateOf": f"T-{old[first]:04d}"})},
        )

    command.upgrade(alembic_cfg, "42c869a02abe")
    with engine.begin() as conn:
        new = dict(conn.execute(text("SELECT id, number FROM ticket")).all())
        assert all(
            len(n) == 8 and set(n) <= set("23456789ABCDEFGHJKMNPQRSTUVWXYZ") for n in new.values()
        )
        assert new[first] != new[second]
        assert (
            conn.execute(
                text("SELECT payload ->> 'duplicateOf' FROM ticket_event WHERE ticket_id = :t"),
                {"t": second},
            ).scalar_one()
            == f"T-{new[first]}"
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM pg_class WHERE relname = 'ticket_number_seq'")
            ).scalar_one()
            == 0
        )

    command.downgrade(alembic_cfg, "b4b30d8dba4d")
    with engine.begin() as conn:
        assert dict(conn.execute(text("SELECT id, number FROM ticket")).all()) == {
            first: 1,
            second: 2,
        }
        conn.execute(text("DELETE FROM ticket"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_finance_export_permission_rename(alembic_cfg: Config, engine: Engine) -> None:
    """Migration c3ee58a9d4df renames `budget.export` to `finance.export` in every role.

    A role with the old key gets the new one, a role with both keeps one row, and a role
    without the key gets nothing (spec 003016). The downgrade gives the old key back.
    """
    _down(alembic_cfg, engine, "7b3d9e5a2c18")

    def _perms(conn: Connection, role: object) -> list[str]:
        return list(
            conn.execute(
                text(
                    "SELECT permission FROM role_permission WHERE role_id = :r "
                    "AND permission IN ('budget.export', 'finance.export', 'budget.view') "
                    "ORDER BY permission"
                ),
                {"r": role},
            ).scalars()
        )

    with engine.begin() as conn:
        roles = {
            key: conn.execute(
                text("INSERT INTO role (key) VALUES (:k) RETURNING id"), {"k": key}
            ).scalar_one()
            for key in ("kasse-export", "kasse-both", "kasse-view")
        }
        for key, perm in (
            ("kasse-export", "budget.export"),
            ("kasse-both", "budget.export"),
            ("kasse-both", "finance.export"),
            ("kasse-view", "budget.view"),
        ):
            conn.execute(
                text("INSERT INTO role_permission (role_id, permission) VALUES (:r, :p)"),
                {"r": roles[key], "p": perm},
            )

    command.upgrade(alembic_cfg, "c3ee58a9d4df")
    with engine.connect() as conn:
        assert _perms(conn, roles["kasse-export"]) == ["finance.export"]
        assert _perms(conn, roles["kasse-both"]) == ["finance.export"]
        assert _perms(conn, roles["kasse-view"]) == ["budget.view"]
        assert (
            conn.execute(
                text("SELECT count(*) FROM role_permission WHERE permission = 'budget.export'")
            ).scalar_one()
            == 0
        )

    command.downgrade(alembic_cfg, "7b3d9e5a2c18")
    with engine.begin() as conn:
        assert _perms(conn, roles["kasse-export"]) == ["budget.export"]
        conn.execute(text("DELETE FROM role WHERE key LIKE 'kasse-%'"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_paperless_open_antrag_jobs_dropped(alembic_cfg: Config, engine: Engine) -> None:
    """Migration e5a1c7d93b20 deletes the open Paperless jobs of Anträge.

    Each job of kind `application` or `attachment` that is not filed goes, so the worker
    of that time opened one job per end state anew. A filed job and a job of another kind
    stay.
    """
    _down(alembic_cfg, engine, "c3ee58a9d4df")
    rows = (
        ("application", "pending"),
        ("application", "uploaded"),
        ("application", "failed"),
        ("application", "filed"),
        ("attachment", "failed"),
        ("attachment", "filed"),
        ("protocol", "failed"),
    )
    with engine.begin() as conn:
        for kind, state in rows:
            conn.execute(
                text(
                    "INSERT INTO paperless_filing (kind, element_id, source_id, source_at, state) "
                    "VALUES (:k, gen_random_uuid(), gen_random_uuid(), now(), :s)"
                ),
                {"k": kind, "s": state},
            )

    command.upgrade(alembic_cfg, "e5a1c7d93b20")
    with engine.begin() as conn:
        kept = conn.execute(
            text("SELECT kind, state FROM paperless_filing ORDER BY kind, state")
        ).all()
        assert [tuple(row) for row in kept] == [
            ("application", "filed"),
            ("attachment", "filed"),
            ("protocol", "failed"),
        ]
        conn.execute(text("DELETE FROM paperless_filing"))
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_paperless_links_only(alembic_cfg: Config, engine: Engine) -> None:
    """Migration d81e5b3c0a47 drops the filing of Paperless (spec 002762).

    The table `paperless_filing`, the filing switches and the link switch go; the address,
    the token and the switch of the insert stay. The downgrade brings the table and the
    columns back.
    """

    def _columns(conn: Connection) -> set[str]:
        return set(
            conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'paperless_settings'"
                )
            ).scalars()
        )

    def _has_filing(conn: Connection) -> bool:
        return conn.execute(text("SELECT to_regclass('paperless_filing')")).scalar() is not None

    gone = {
        "file_protocols",
        "protocols_since",
        "file_applications",
        "applications_since",
        "file_plans",
        "plans_since",
        "file_documents",
        "documents_since",
        "link_enabled",
    }
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        assert not _has_filing(conn)
        columns = _columns(conn)
        assert not gone & columns
        assert {"base_url", "public_url", "token", "insert_enabled"} <= columns

    _down(alembic_cfg, engine, "7f3c1a9e2b54")
    with engine.begin() as conn:
        assert _has_filing(conn)
        assert gone <= _columns(conn)
        conn.execute(
            text(
                "INSERT INTO paperless_filing (kind, element_id, source_id, source_at, state) "
                "VALUES ('document', gen_random_uuid(), gen_random_uuid(), now(), 'pending')"
            )
        )
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        assert not _has_filing(conn)


def test_event_cards_become_events(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 7c4e2a9d1b85 makes an Event of each card with event data (spec 003031).

    A card in the done column of a free board without a team entry gets the status
    ``settled``, its series, its link, a new team with the name of the board and a link to
    its Event. The card stays and loses its event data.
    """
    _down(alembic_cfg, engine, "5d8c2a7e41f3")
    with engine.begin() as conn:
        creator = conn.execute(
            text("INSERT INTO principal (sub) VALUES ('event-card') RETURNING id")
        ).scalar_one()
        gremium = conn.execute(
            text("INSERT INTO gremium (name, slug) VALUES ('G', 'g-event') RETURNING id")
        ).scalar_one()
        board = conn.execute(
            text("INSERT INTO todo_board (name, kind) VALUES ('Feste', 'free') RETURNING id")
        ).scalar_one()
        done = conn.execute(
            text(
                "INSERT INTO todo_column (board_id, name, position, is_done) "
                "VALUES (:b, 'Erledigt', 0, true) RETURNING id"
            ),
            {"b": board},
        ).scalar_one()
        card = conn.execute(
            text(
                "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
                "VALUES (:b, :c, 'Sommerfest', 'a', :p) RETURNING id"
            ),
            {"b": board, "c": done, "p": creator},
        ).scalar_one()
        series = conn.execute(
            text("INSERT INTO todo_event_series (name) VALUES ('Feste') RETURNING id")
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO todo_card_event (card_id, starts_on, place, series_id) "
                "VALUES (:c, '2026-06-20', 'Wiese', :s)"
            ),
            {"c": card, "s": series},
        )
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) "
                "VALUES ('gremium', :g, 'todo', :c, :p)"
            ),
            {"g": gremium, "c": card, "p": creator},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        event = conn.execute(
            text(
                "SELECT e.id, e.title, e.status, e.series_id, e.place, e.created_by, t.name "
                "FROM event e JOIN team t ON t.id = e.team_id WHERE e.title = 'Sommerfest'"
            )
        ).one()
        links = set(
            conn.execute(
                text(
                    "SELECT a_kind, b_kind FROM link WHERE (a_kind = 'event' AND a_id = :e) "
                    "OR (b_kind = 'event' AND b_id = :e)"
                ),
                {"e": event[0]},
            ).all()
        )
        manager = conn.execute(
            text(
                "SELECT m.role FROM team_member m JOIN event e ON e.team_id = m.team_id "
                "WHERE e.id = :e AND m.principal_id = :p"
            ),
            {"e": event[0], "p": creator},
        ).scalar_one()
        card_kept = conn.execute(
            text("SELECT count(*) FROM todo_card WHERE id = :c"), {"c": card}
        ).scalar_one()
        old = conn.execute(text("SELECT to_regclass('todo_card_event')")).scalar_one()
    assert event[1:] == ("Sommerfest", "settled", series, "Wiese", creator, "Feste")
    assert {frozenset(tuple(pair)) for pair in links} == {
        frozenset({"event", "gremium"}),
        frozenset({"event", "todo"}),
    }
    assert manager == "manager"
    assert card_kept == 1
    assert old is None


def test_drop_tickets(alembic_cfg: Config, engine: Engine) -> None:
    """Migration fb614779595e removes the tickets and makes the board a team board.

    (spec 003282, 003283). The revision before it still has the ticket tables and the
    board kind ``permission``. The test fills a ticket with a file, a link, a filing, the
    switches, the permissions, a webhook and the site keys, runs the upgrade and finds no
    ticket row and no ticket key. The holder of ``ticket.manage`` is a manager of the new
    team ``Plattform``, and the team owns the board.
    """
    _down(alembic_cfg, engine, "42c869a02abe")
    with engine.begin() as conn:
        holder = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"mig-ticket-{uuid.uuid4()}"},
        ).scalar_one()
        role = conn.execute(
            text("INSERT INTO role (key) VALUES (:k) RETURNING id"),
            {"k": f"ticket_role_{uuid.uuid4().hex[:8]}"},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO role_permission (role_id, permission) VALUES (:r, 'ticket.manage')"),
            {"r": role},
        )
        conn.execute(
            text("INSERT INTO role_assignment (principal_id, role_id) VALUES (:p, :r)"),
            {"p": holder, "r": role},
        )
        board = conn.execute(
            text(
                "INSERT INTO todo_board (name, kind, permission) "
                "VALUES ('Plattform', 'permission', 'ticket.manage') RETURNING id"
            )
        ).scalar_one()
        area = conn.execute(
            text("INSERT INTO ticket_area (name) VALUES (:n) RETURNING id"),
            {"n": f"Bereich {uuid.uuid4()}"},
        ).scalar_one()
        ticket = conn.execute(
            text(
                "INSERT INTO ticket (number, area_id, title, body, reporter_principal_id) "
                "VALUES ('MIGTICK1', :a, 'Upload', 'hängt', :p) RETURNING id"
            ),
            {"a": area, "p": holder},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO attachment (ticket_id, filename, mime, size, storage_key) "
                "VALUES (:t, 'a.txt', 'text/plain', 1, 'tickets/a')"
            ),
            {"t": ticket},
        )
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) "
                "VALUES ('ticket', :t, 'gremium', gen_random_uuid(), :p)"
            ),
            {"t": ticket, "p": holder},
        )
        conn.execute(
            text(
                "INSERT INTO notification_preference (principal_id, kind, enabled) "
                "VALUES (:p, 'ticket_created', false), (:p, 'comment', false)"
            ),
            {"p": holder},
        )
        conn.execute(
            text("INSERT INTO mail_template (key) VALUES ('ticket_created') ON CONFLICT DO NOTHING")
        )
        webhook = conn.execute(
            text(
                "INSERT INTO webhook (name, url, subscriptions) VALUES ('w', 'https://e.org', "
                "CAST(:s AS jsonb)) RETURNING id"
            ),
            {
                "s": json.dumps(
                    [{"event": "ticket.created", "fields": []}, {"event": "order.created"}]
                )
            },
        ).scalar_one()
        conn.execute(
            text("UPDATE gremium_role SET permissions = permissions || '[\"ticket.work\"]'::jsonb")
        )
        conn.execute(
            text(
                "UPDATE site_config_version SET branding = branding || "
                '\'{"tickets": {"notifyNew": true}, "features": {"tickets": true}}\'::jsonb'
            )
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        owner = conn.execute(
            text(
                "SELECT b.kind, t.name, s.team_id, m.role FROM todo_board b "
                "JOIN team t ON t.id = b.team_id "
                "LEFT JOIN team_meeting_settings s ON s.team_id = t.id "
                "JOIN team_member m ON m.team_id = t.id AND m.principal_id = :p "
                "WHERE b.id = :b"
            ),
            {"b": board, "p": holder},
        ).one()
        tables = conn.execute(
            text("SELECT count(*) FROM pg_tables WHERE tablename LIKE 'ticket%'")
        ).scalar_one()
        links = conn.execute(
            text("SELECT count(*) FROM link WHERE a_kind = 'ticket' OR b_kind = 'ticket'")
        ).scalar_one()
        kinds = set(
            conn.execute(
                text("SELECT kind FROM notification_preference WHERE principal_id = :p"),
                {"p": holder},
            ).scalars()
        )
        templates = conn.execute(
            text("SELECT count(*) FROM mail_template WHERE key = 'ticket_created'")
        ).scalar_one()
        events = conn.execute(
            text("SELECT subscriptions FROM webhook WHERE id = :w"), {"w": webhook}
        ).scalar_one()
        grants = conn.execute(
            text(
                "SELECT (SELECT count(*) FROM role_permission WHERE permission LIKE 'ticket.%') "
                "+ (SELECT count(*) FROM gremium_role WHERE permissions ? 'ticket.work')"
            )
        ).scalar_one()
        site = conn.execute(
            text(
                "SELECT count(*) FROM site_config_version "
                "WHERE branding ? 'tickets' OR COALESCE(branding -> 'features', '{}') ? 'tickets'"
            )
        ).scalar_one()
        files = conn.execute(
            text("SELECT count(*) FROM attachment WHERE storage_key = 'tickets/a'")
        ).scalar_one()
    assert tuple(owner) == ("team", "Plattform", None, "manager")
    assert (tables, links, templates, grants, site, files) == (0, 0, 0, 0, 0, 0)
    assert kinds == {"comment"}
    assert events == [{"event": "order.created"}]

    command.downgrade(alembic_cfg, "42c869a02abe")
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM webhook WHERE id = :w"), {"w": webhook})
        conn.execute(text("DELETE FROM todo_board WHERE id = :b"), {"b": board})
        conn.execute(
            text(
                "DELETE FROM team_membership m USING team_role r, team t "
                "WHERE m.role_id = r.id AND r.team_id = t.id "
                "AND t.name = 'Plattform' "
                "AND NOT EXISTS (SELECT 1 FROM team_meeting_settings s WHERE s.team_id = t.id)"
            )
        )
        conn.execute(
            text(
                "DELETE FROM team t WHERE t.name = 'Plattform' "
                "AND NOT EXISTS (SELECT 1 FROM team_meeting_settings s WHERE s.team_id = t.id)"
            )
        )
        conn.execute(text("DELETE FROM principal WHERE id = :p"), {"p": holder})
        conn.execute(text("DELETE FROM role WHERE id = :r"), {"r": role})


def test_document_version_signer_key(
    alembic_cfg: Config, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Migration 8c82b18747ce (spec 003474).

    The upgrade adds `signer_key` and `signer_name` and writes the key of the platform into
    each version with the state `signed`. An uploaded version stays without a key.
    """
    import base64

    from app.settings import get_settings

    _down(alembic_cfg, engine, "57ec84701455")
    with engine.begin() as conn:
        doc = conn.execute(
            text(
                "INSERT INTO document (number, format, current) "
                "VALUES ('MIGSIGN1', 'form', 2) RETURNING id"
            )
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO document_version (document_id, number, origin, storage_key, size, "
                "signature) VALUES (:d, 1, 'generated', 'a', 1, 'signed'), "
                "(:d, 2, 'uploaded', 'b', 1, 'absent')"
            ),
            {"d": doc},
        )
    monkeypatch.setenv("DOCUMENT_SIGNING_KEY", base64.b64encode(b"k" * 32).decode())
    monkeypatch.setenv("DOCUMENT_SIGNING_KEY_NAME", "platform")
    get_settings.cache_clear()
    try:
        command.upgrade(alembic_cfg, "8c82b18747ce")
    finally:
        get_settings.cache_clear()
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT number, signer_key, signer_name FROM document_version "
                "WHERE document_id = :d ORDER BY number"
            ),
            {"d": doc},
        ).all()
        conn.execute(text("DELETE FROM document WHERE id = :d"), {"d": doc})
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    raw = (
        Ed25519PrivateKey.from_private_bytes(b"k" * 32)
        .public_key()
        .public_bytes(Encoding.Raw, PublicFormat.Raw)
    )
    assert [tuple(r) for r in rows] == [
        (1, base64.b64encode(raw).decode(), "platform"),
        (2, None, None),
    ]
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_team_model(alembic_cfg: Config, engine: Engine) -> None:
    """Migration 7b2b903d54bd takes the old groups into the team model.

    (spec 003525, 003560, 003561, 003562, 003588). A Gremium becomes a team with its own
    id and takes its own team in; its roles keep their ids and get the base rights; an
    IdP membership becomes a membership with the source ``oidc``; the pool becomes the
    role ``vertretung`` with the represented member; a global role becomes a role of the
    root team with the renamed keys; a bootstrap assignment keeps its source; a free board
    becomes a team with only the feature ``board``; each reference to a Gremium points to
    its team, which holds the meeting settings. The downgrade restores the own team, also
    for a team with meetings that came after the upgrade, and keeps its board.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    with engine.begin() as conn:

        def one(sql: str, **params: object) -> uuid.UUID:
            return conn.execute(text(sql), params).scalar_one()

        tag = uuid.uuid4().hex[:8]
        alice = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=f"a-{tag}")
        bob = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=f"b-{tag}")
        gremium = one(
            "INSERT INTO gremium (name, slug) VALUES ('Rat', :s) RETURNING id", s=f"rat-{tag}"
        )
        own = one("INSERT INTO team (gremium_id) VALUES (:g) RETURNING id", g=gremium)
        info_board = one(
            "INSERT INTO todo_board (name, kind, team_id) VALUES ('B', 'team', :t) RETURNING id",
            t=own,
        )
        vorstand = one(
            "INSERT INTO gremium_role (gremium_id, key, permissions) "
            'VALUES (:g, :k, \'["session.manage", "vote.cast"]\'::jsonb) RETURNING id',
            g=gremium,
            k=f"v-{tag}",
        )
        conn.execute(
            text(
                "INSERT INTO gremium_membership (principal_id, gremium_id, gremium_role_id) "
                "VALUES (:p, :g, :r)"
            ),
            {"p": alice, "g": gremium, "r": vorstand},
        )
        conn.execute(
            text(
                "INSERT INTO delegation_substitute "
                "(gremium_id, member_principal_id, substitute_principal_id) VALUES (:g, :m, :s)"
            ),
            {"g": gremium, "m": alice, "s": bob},
        )
        role = one("INSERT INTO role (key) VALUES (:k) RETURNING id", k=f"fin-{tag}")
        conn.execute(
            text(
                "INSERT INTO role_permission (role_id, permission) "
                "VALUES (:r, 'budget.book'), (:r, 'privacy.manage'), (:r, 'todo.all'), "
                "(:r, 'gremien.gremium_roles'), (:r, 'admin.calendars')"
            ),
            {"r": role},
        )
        conn.execute(
            text("INSERT INTO role_assignment (principal_id, role_id) VALUES (:p, :r)"),
            {"p": bob, "r": role},
        )
        conn.execute(
            text("INSERT INTO group_mapping (oidc_group, role_id) VALUES (:g, :r)"),
            {"g": f"grp-{tag}", "r": role},
        )
        free = one(
            "INSERT INTO todo_board (name, kind) VALUES (:n, 'free') RETURNING id", n=f"Frei {tag}"
        )
        conn.execute(
            text(
                "INSERT INTO todo_board_entry (board_id, principal_id, role) "
                "VALUES (:b, :p, 'read'), (:b, :q, 'manage')"
            ),
            {"b": free, "p": alice, "q": bob},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        team = conn.execute(
            text(
                "SELECT t.features, s.team_id, t.slug FROM team t "
                "LEFT JOIN team_meeting_settings s ON s.team_id = t.id WHERE t.id = :g"
            ),
            {"g": gremium},
        ).one()
        targets = set(
            conn.execute(
                text(
                    "SELECT DISTINCT con.confrelid::regclass::text FROM pg_constraint con "
                    "JOIN pg_attribute a ON a.attrelid = con.conrelid "
                    "AND a.attnum = ANY (con.conkey) "
                    "WHERE con.contype = 'f' AND a.attname IN ('gremium_id', 'vote_gremium_id') "
                    "AND con.conrelid::regclass::text IN ('meeting', 'application', 'budget')"
                )
            ).scalars()
        )
        board_team = conn.execute(
            text("SELECT team_id FROM todo_board WHERE id = :b"), {"b": info_board}
        ).scalar_one()
        alias = conn.execute(
            text("SELECT team_id FROM team_id_alias WHERE old_id = :o"), {"o": own}
        ).scalar_one()
        perms = set(
            conn.execute(
                text("SELECT permission FROM team_role_permission WHERE role_id = :r"),
                {"r": vorstand},
            ).scalars()
        )
        member = conn.execute(
            text("SELECT source FROM team_membership WHERE principal_id = :p AND role_id = :r"),
            {"p": alice, "r": vorstand},
        ).scalar_one()
        pool = conn.execute(
            text(
                "SELECT r.key, r.source, x.principal_id FROM team_membership m "
                "JOIN team_role r ON r.id = m.role_id "
                "JOIN team_membership_represents x ON x.membership_id = m.id "
                "WHERE m.principal_id = :p AND r.team_id = :g"
            ),
            {"p": bob, "g": gremium},
        ).one()
        pool_perms = set(
            conn.execute(
                text(
                    "SELECT p.permission FROM team_role_permission p "
                    "JOIN team_role r ON r.id = p.role_id "
                    "WHERE r.team_id = :g AND r.key = 'vertretung'"
                ),
                {"g": gremium},
            ).scalars()
        )
        global_role = conn.execute(
            text(
                "SELECT t.is_root, t.slug FROM team_role r JOIN team t ON t.id = r.team_id "
                "WHERE r.id = :r"
            ),
            {"r": role},
        ).one()
        global_perms = set(
            conn.execute(
                text("SELECT permission FROM team_role_permission WHERE role_id = :r"),
                {"r": role},
            ).scalars()
        )
        bootstrap = conn.execute(
            text("SELECT source FROM team_membership WHERE principal_id = :p AND role_id = :r"),
            {"p": bob, "r": role},
        ).scalar_one()
        mapping = conn.execute(
            text("SELECT count(*) FROM oidc_mapping WHERE oidc_group = :g AND role_id = :r"),
            {"g": f"grp-{tag}", "r": role},
        ).scalar_one()
        free_team = conn.execute(
            text(
                "SELECT b.kind, t.features FROM todo_board b JOIN team t ON t.id = b.team_id "
                "WHERE b.id = :b"
            ),
            {"b": free},
        ).one()
        free_roles = dict(
            conn.execute(
                text(
                    "SELECT m.principal_id, r.key FROM todo_board b "
                    "JOIN team_role r ON r.team_id = b.team_id "
                    "JOIN team_membership m ON m.role_id = r.id WHERE b.id = :b"
                ),
                {"b": free},
            ).all()
        )
    assert (list(team[0]), team[1], team[2]) == (
        ["meetings", "board", "info", "calendar", "substitutes"],
        gremium,
        f"rat-{tag}",
    )
    assert targets == {"team"}
    assert board_team == gremium
    assert alias == gremium
    assert perms == {
        "session.manage",
        "vote.cast",
        "agenda.write",
        "team.view",
        "meeting.view",
        "todo.read",
    }
    assert member == "oidc"
    assert tuple(pool) == ("vertretung", "manual", alice)
    assert pool_perms == {
        "delegation.substitute",
        "team.view",
        "meeting.view",
        "todo.read",
        "todo.write",
    }
    assert tuple(global_role) == (True, "organisation")
    assert global_perms == {
        "budget.book",
        "invoice.manage",
        "privacy.erase",
        "privacy.export",
        "admin.privacy",
        "todo.read",
        "todo.write",
        "team.roles",
        "admin.calendars",
    }
    assert bootstrap == "bootstrap"
    assert mapping == 1
    assert (free_team[0], list(free_team[1])) == ("team", ["board"])
    assert free_roles == {alice: "lesen", bob: "verwalten"}

    with engine.begin() as conn:
        late = conn.execute(
            text(
                "INSERT INTO team (name, slug, features) "
                "VALUES ('Neu', :s, '{meetings,board,info,calendar}') RETURNING id"
            ),
            {"s": f"neu-{tag}"},
        ).scalar_one()
        conn.execute(text("INSERT INTO team_meeting_settings (team_id) VALUES (:t)"), {"t": late})
        late_board = conn.execute(
            text(
                "INSERT INTO todo_board (name, kind, team_id) VALUES ('N', 'team', :t) RETURNING id"
            ),
            {"t": late},
        ).scalar_one()
    command.downgrade(alembic_cfg, "8c82b18747ce")
    with engine.connect() as conn:
        back = conn.execute(
            text("SELECT t.id FROM todo_board b JOIN team t ON t.id = b.team_id WHERE b.id = :b"),
            {"b": info_board},
        ).scalar_one()
        free_kind = conn.execute(
            text("SELECT kind FROM todo_board WHERE id = :b"), {"b": free}
        ).scalar_one()
        late_owner = conn.execute(
            text(
                "SELECT t.gremium_id FROM todo_board b JOIN team t ON t.id = b.team_id "
                "WHERE b.id = :b"
            ),
            {"b": late_board},
        ).scalar_one()
    assert back == own
    assert free_kind == "free"
    assert late_owner == late
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)


def test_a_team_entry_of_a_board_counts_only_the_old_members(
    alembic_cfg: Config, engine: Engine
) -> None:
    """The members of a team entry are the members before the migration (spec 003588).

    Three teams share their boards in a ring. A person who reads the board of one team by
    an entry is no member of it, so the entry of that team on the next board leaves the
    person out, for each order of the boards.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    with engine.begin() as conn:

        def one(sql: str, **params: object) -> uuid.UUID:
            return conn.execute(text(sql), params).scalar_one()

        def ring_team(name: str) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
            tag = f"{name}-{uuid.uuid4().hex[:8]}"
            person = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=tag)
            gremium = one("INSERT INTO gremium (name, slug) VALUES (:s, :s) RETURNING id", s=tag)
            team = one("INSERT INTO team (gremium_id) VALUES (:g) RETURNING id", g=gremium)
            role = one(
                "INSERT INTO gremium_role (gremium_id, key, permissions) "
                "VALUES (:g, 'member', '[]'::jsonb) RETURNING id",
                g=gremium,
            )
            conn.execute(
                text(
                    "INSERT INTO gremium_membership (principal_id, gremium_id, gremium_role_id) "
                    "VALUES (:p, :g, :r)"
                ),
                {"p": person, "g": gremium, "r": role},
            )
            board = one(
                "INSERT INTO todo_board (name, kind, team_id) VALUES (:n, 'team', :t) RETURNING id",
                n=tag,
                t=team,
            )
            return person, team, board

        ring = [ring_team(name) for name in ("a", "b", "c")]
        for (_, _, board), (_, guest_team, _) in zip(ring, ring[1:] + ring[:1], strict=True):
            conn.execute(
                text(
                    "INSERT INTO todo_board_entry (board_id, team_id, role) VALUES (:b, :t, 'edit')"
                ),
                {"b": board, "t": guest_team},
            )
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        found = [
            set(
                conn.execute(
                    text(
                        "SELECT m.principal_id FROM todo_board b "
                        "JOIN team_role r ON r.team_id = b.team_id "
                        "JOIN team_membership m ON m.role_id = r.id "
                        "WHERE b.id = :b AND r.key = 'board-bearbeiten'"
                    ),
                    {"b": board},
                ).scalars()
            )
            for _, _, board in ring
        ]
    persons = [person for person, _, _ in ring]
    assert found == [{persons[1]}, {persons[2]}, {persons[0]}]


_OLD_ROLE_TABLES = (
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
)


def test_old_role_tables_go_and_come_back_with_the_role_admin(
    alembic_cfg: Config, engine: Engine
) -> None:
    """89ccf09d67b8 deletes the eleven old tables; its downgrade makes them again.

    The downgrade gives each table back (spec 003564) with its columns and constraints.
    Nine have no row. ``role`` holds only the role ``admin``, with the id of the role
    ``admin`` of the root team and each key of the old catalogue, so the bootstrap of an
    older release makes an admin again.
    """
    _down(alembic_cfg, engine, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM role")).scalar_one() > 0
    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        found = [
            name
            for name in _OLD_ROLE_TABLES
            if conn.execute(text("SELECT to_regclass(:t)"), {"t": name}).scalar_one()
        ]
        admin = conn.execute(
            text(
                "SELECT r.id FROM team_role r JOIN team t ON t.id = r.team_id "
                "WHERE t.is_root AND r.key = 'admin'"
            )
        ).scalar_one()
    assert found == []
    command.downgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        counts = {
            name: conn.execute(text(f"SELECT count(*) FROM {name}")).scalar_one()
            for name in _OLD_ROLE_TABLES
        }
        roles = conn.execute(text("SELECT id, key FROM role")).all()
        keys = set(conn.execute(text("SELECT permission FROM role_permission")).scalars())
    assert counts == dict.fromkeys(_OLD_ROLE_TABLES, 0) | {"role": 1, "role_permission": 68}
    assert [tuple(row) for row in roles] == [(admin, "admin")]
    assert {"admin.roles", "admin.gremien", "privacy.manage", "todo.all"} <= keys


def test_team_names_rename_stored_names(alembic_cfg: Config, engine: Engine) -> None:
    """1c4971716c7c gives each stored old name its new name and leaves the audit log alone.

    Spec 003703: a flow, a form, a mail template, a link, an OAuth scope and a UI text
    override with an old name read the new name after the upgrade; the downgrade gives
    the old names back; the count and the hashes of the audit entries stay the same.
    """
    command.downgrade(alembic_cfg, "89ccf09d67b8")
    with engine.begin() as conn:
        principal = conn.execute(
            text("INSERT INTO principal (sub) VALUES ('names-1') RETURNING id")
        ).scalar_one()
        team = conn.execute(text("INSERT INTO team (name) VALUES ('N') RETURNING id")).scalar_one()
        flow = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (9001) RETURNING id")
        ).scalar_one()
        state = conn.execute(
            text(
                "INSERT INTO state (flow_version_id, key, config) VALUES "
                "(:f, 'n1', CAST(:c AS jsonb)) RETURNING id"
            ),
            {"f": flow, "c": json.dumps({"gremiumId": str(team), "gremiumSource": "budget"})},
        ).scalar_one()
        transition = conn.execute(
            text(
                "INSERT INTO transition (flow_version_id, from_state_id, to_state_id, guard, "
                "actions) VALUES (:f, :s, :s, CAST(:g AS jsonb), CAST(:a AS jsonb)) RETURNING id"
            ),
            {
                "f": flow,
                "s": state,
                "g": json.dumps({"isInCommittee": True}),
                "a": json.dumps([{"type": "assignBudgetFromApplicantGremium"}]),
            },
        ).scalar_one()
        form = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) VALUES (:t, 1) "
                "RETURNING id"
            ),
            {"t": _new_type(conn)},
        ).scalar_one()
        field = conn.execute(
            text(
                "INSERT INTO form_field (form_version_id, key, type) VALUES "
                "(:f, 'g', 'gremium_select') RETURNING id"
            ),
            {"f": form},
        ).scalar_one()
        mail = conn.execute(
            text(
                "INSERT INTO mail_template (key, body_i18n) VALUES "
                "('gremium_digest', CAST(:b AS jsonb)) RETURNING id"
            ),
            {"b": json.dumps({"de": "Hallo {{ gremiumName }}, Gremium"})},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) VALUES "
                "('gremium', :t, 'url', gen_random_uuid(), :p)"
            ),
            {"t": team, "p": principal},
        )
        token = conn.execute(
            text(
                "INSERT INTO oauth_token (principal_id, client_id, access_token_hash, scope) "
                "VALUES (:p, 'c', '\\x01', 'read committees:write') RETURNING id"
            ),
            {"p": principal},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO ui_translation (locale, key, value) VALUES "
                "('de', 'names.test', 'Zu {gremium}')"
            )
        )
        audit_before = conn.execute(
            text(
                "SELECT count(*), md5(string_agg(encode(hash, 'hex'), '' ORDER BY id::text)) "
                "FROM audit_entry"
            )
        ).one()

    def _read(conn) -> dict[str, Any]:
        return {
            "state": conn.execute(
                text("SELECT config FROM state WHERE id = :i"), {"i": state}
            ).scalar_one(),
            "guard": conn.execute(
                text("SELECT guard FROM transition WHERE id = :i"), {"i": transition}
            ).scalar_one(),
            "actions": conn.execute(
                text("SELECT actions FROM transition WHERE id = :i"), {"i": transition}
            ).scalar_one(),
            "field": conn.execute(
                text("SELECT type FROM form_field WHERE id = :i"), {"i": field}
            ).scalar_one(),
            "mail": conn.execute(
                text("SELECT key, body_i18n FROM mail_template WHERE id = :i"), {"i": mail}
            ).one(),
            "link": conn.execute(
                text("SELECT a_kind FROM link WHERE a_id = :t"), {"t": team}
            ).scalar_one(),
            "scope": conn.execute(
                text("SELECT scope FROM oauth_token WHERE id = :i"), {"i": token}
            ).scalar_one(),
            "ui": conn.execute(
                text("SELECT value FROM ui_translation WHERE key = 'names.test'")
            ).scalar_one(),
        }

    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        new = _read(conn)
        audit_after = conn.execute(
            text(
                "SELECT count(*), md5(string_agg(encode(hash, 'hex'), '' ORDER BY id::text)) "
                "FROM audit_entry"
            )
        ).one()
    assert new["state"] == {"teamId": str(team), "teamSource": "budget"}
    assert new["guard"] == {"isInTeam": True}
    assert new["actions"] == [{"type": "assignBudgetFromApplicantTeam"}]
    assert new["field"] == "team_select"
    assert new["mail"][0] == "team_digest"
    assert new["mail"][1] == {"de": "Hallo {{ teamName }}, Gremium"}
    assert new["link"] == "team"
    assert new["scope"] == "read teams:write"
    assert new["ui"] == "Zu {team}"
    assert tuple(audit_after) == tuple(audit_before)

    command.downgrade(alembic_cfg, "89ccf09d67b8")
    with engine.connect() as conn:
        old = _read(conn)
    assert old["state"] == {"gremiumId": str(team), "gremiumSource": "budget"}
    assert old["guard"] == {"isInCommittee": True}
    assert old["actions"] == [{"type": "assignBudgetFromApplicantGremium"}]
    assert old["field"] == "gremium_select"
    assert old["mail"][1] == {"de": "Hallo {{ gremiumName }}, Gremium"}
    assert old["link"] == "gremium"
    assert old["scope"] == "read committees:write"
    command.upgrade(alembic_cfg, "head")


def test_ui_translation_keys_take_the_catalogue_keys(alembic_cfg: Config, engine: Engine) -> None:
    """2aeaa5a457ec gives the overrides the keys of the catalogue (spec 003703).

    A mapped key gets its new key in each locale; a stored new key of a locale stays and the
    old one goes; a key whose text is gone and an unmapped key with an old word go; other
    keys stay. The downgrade gives the renamed overrides their old keys.
    """
    command.downgrade(alembic_cfg, "1c4971716c7c")
    rows = [
        ("de", "admin.budgets.gremien", "Gremien DE"),
        ("en", "admin.budgets.gremien", "Gremien EN"),
        ("de", "admin.deleg.gremium", "alt"),
        ("de", "admin.deleg.team", "neu"),
        ("de", "admin.groupMappings.gremium", "weg"),
        ("de", "publicProtocols.lede", "weg"),
        ("de", "made.up.committeeKey", "weg"),
        ("de", "keys.test.other", "bleibt"),
    ]
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM ui_translation"))
        for locale, key, value in rows:
            conn.execute(
                text("INSERT INTO ui_translation (locale, key, value) VALUES (:l, :k, :v)"),
                {"l": locale, "k": key, "v": value},
            )

    def _read(conn: Connection) -> set[tuple[str, str, str]]:
        found = conn.execute(text("SELECT locale, key, value FROM ui_translation")).all()
        return {(r[0], r[1], r[2]) for r in found}

    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        new = _read(conn)
        left = conn.execute(
            text("SELECT count(*) FROM ui_translation WHERE key ~* '(gremium|gremien|committee)'")
        ).scalar_one()
    assert new == {
        ("de", "admin.budgets.teams", "Gremien DE"),
        ("en", "admin.budgets.teams", "Gremien EN"),
        ("de", "admin.deleg.team", "neu"),
        ("de", "keys.test.other", "bleibt"),
    }
    assert left == 0

    command.downgrade(alembic_cfg, "1c4971716c7c")
    with engine.connect() as conn:
        old = _read(conn)
    assert old == {
        ("de", "admin.budgets.gremien", "Gremien DE"),
        ("en", "admin.budgets.gremien", "Gremien EN"),
        ("de", "admin.deleg.gremium", "neu"),
        ("de", "keys.test.other", "bleibt"),
    }
    command.upgrade(alembic_cfg, "head")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM ui_translation"))


def test_predecessor_links_become_links(alembic_cfg: Config, engine: Engine) -> None:
    """Migration e376d9a66ce2 copies each stored Vorgänger to ``link`` (spec 003523).

    One pair becomes a link with the time and the setter of the Vorgänger. A pair that
    already has a link and a pair without a known principal are not copied. Both
    Vorgänger tables are gone after the upgrade. The test cleans up ``principal`` itself.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    setter = f"mig-pred-{uuid.uuid4()}"
    with engine.begin() as conn:
        pid = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"), {"s": setter}
        ).scalar_one()
        type_id = _new_type(conn)
        fv = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) "
                "VALUES (:t, 1) RETURNING id"
            ),
            {"t": type_id},
        ).scalar_one()
        flv = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (1) RETURNING id")
        ).scalar_one()
        apps = [
            conn.execute(
                text(
                    "INSERT INTO application (type_id, form_version_id, flow_version_id) "
                    "VALUES (:t, :fv, :flv) RETURNING id"
                ),
                {"t": type_id, "fv": fv, "flv": flv},
            ).scalar_one()
            for _ in range(6)
        ]
        at = "2026-11-08 10:00:00+00"
        pairs = [(apps[1], apps[0], setter), (apps[3], apps[2], setter), (apps[5], apps[4], None)]
        for app, pred, by in pairs:
            conn.execute(
                text(
                    "INSERT INTO application_link (application_id, predecessor_id, linked_by, "
                    "linked_at) VALUES (:a, :p, :b, :at)"
                ),
                {"a": app, "p": pred, "b": by, "at": at},
            )
        first, second = sorted([apps[2], apps[3]], key=str)
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) "
                "VALUES ('application', :a, 'application', :b, :p)"
            ),
            {"a": first, "b": second, "p": pid},
        )

    command.upgrade(alembic_cfg, "head")
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT a_id, b_id, created_by, created_at = CAST(:at AS timestamptz) "
                "FROM link WHERE a_kind = 'application' AND created_by = :p ORDER BY created_at"
            ),
            {"p": pid, "at": at},
        ).all()
        tables = [
            conn.execute(text(f"SELECT to_regclass('{name}')")).scalar_one()
            for name in ("application_link", "application_link_event")
        ]
        unknown = conn.execute(
            text("SELECT count(*) FROM link WHERE a_id IN (:a, :b) OR b_id IN (:a, :b)"),
            {"a": apps[4], "b": apps[5]},
        ).scalar_one()
        conn.execute(text("DELETE FROM link WHERE created_by = :p"), {"p": pid})
        conn.execute(text("DELETE FROM principal WHERE id = :p"), {"p": pid})
    low, high = sorted([apps[0], apps[1]], key=str)
    assert sorted((tuple(r) for r in rows), key=str) == sorted(
        [(low, high, pid, True), (first, second, pid, False)], key=str
    )
    assert tables == [None, None]
    assert unknown == 0


#: Old key -> new key, the table of spec 003596.
_KEY_NAMES: tuple[tuple[str, str], ...] = (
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


def test_permission_keys_take_their_new_names(alembic_cfg: Config, engine: Engine) -> None:
    """c7a7f5dba373 gives each stored permission key its new name (spec 003596).

    A role with each old key holds each new key, and ``org.audit.view`` once. A recipient
    with the ``ref`` ``privacy.erase`` in a state, in a transition and in a snapshot has
    the ``ref`` ``org.privacy.erase``. An override of ``admin.perm.budget.book`` has the
    new key, and of the two audit overrides the one of ``audit.read`` stays. The role
    ``admin`` of the root team gets ``org.admin.staff.manage`` and no ``org.staff`` key
    (spec 003539). The count and the hashes of the audit entries stay the same. The
    downgrade gives the old keys back.
    """
    command.downgrade(alembic_cfg, "2aeaa5a457ec")
    old_keys = {old for old, _ in _KEY_NAMES}
    new_keys = {new for _, new in _KEY_NAMES}
    recipient = {"kind": "permission", "ref": "privacy.erase"}
    other = {"kind": "role", "ref": "privacy.erase"}
    notify = [{"type": "notify", "templateKey": "x", "recipients": [recipient, other]}]
    snapshot = {"states": [{"key": "s", "tasks": [{"recipients": [recipient]}]}]}
    entity = f"keys-{uuid.uuid4()}"
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM ui_translation"))
        team = conn.execute(text("INSERT INTO team (name) VALUES ('K') RETURNING id")).scalar_one()

        def _role(key: str, perms: set[str]) -> Any:
            role = conn.execute(
                text("INSERT INTO team_role (team_id, key) VALUES (:t, :k) RETURNING id"),
                {"t": team, "k": key},
            ).scalar_one()
            for perm in perms:
                conn.execute(
                    text("INSERT INTO team_role_permission (role_id, permission) VALUES (:r, :p)"),
                    {"r": role, "p": perm},
                )
            return role

        every = _role("every", old_keys | {"team.view"})
        verify = _role("verify", {"audit.verify"})
        stale = _role("stale", {"no.such_key", "team.view"})
        flow = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (9002) RETURNING id")
        ).scalar_one()
        state = conn.execute(
            text(
                "INSERT INTO state (flow_version_id, key, config) VALUES "
                "(:f, 'k1', CAST(:c AS jsonb)) RETURNING id"
            ),
            {"f": flow, "c": json.dumps({"tasks": [{"recipients": [recipient]}]})},
        ).scalar_one()
        transition = conn.execute(
            text(
                "INSERT INTO transition (flow_version_id, from_state_id, to_state_id, actions) "
                "VALUES (:f, :s, :s, CAST(:a AS jsonb)) RETURNING id"
            ),
            {"f": flow, "s": state, "a": json.dumps(notify)},
        ).scalar_one()
        revision = conn.execute(
            text(
                "INSERT INTO config_revision (entity_type, entity_id, version, snapshot) "
                "VALUES ('flow', :e, 1, CAST(:s AS jsonb)) RETURNING id"
            ),
            {"e": entity, "s": json.dumps(snapshot)},
        ).scalar_one()
        for locale, key, value in (
            ("de", "admin.perm.budget.book", "Buchen DE"),
            ("de", "admin.perm.audit.read", "Lesen"),
            ("de", "admin.perm.audit.verify", "Prüfen"),
            ("en", "admin.perm.audit.verify", "Check"),
            ("de", "admin.teamPerm.vote.cast", "Stimme"),
            ("de", "keys.test.other", "bleibt"),
        ):
            conn.execute(
                text("INSERT INTO ui_translation (locale, key, value) VALUES (:l, :k, :v)"),
                {"l": locale, "k": key, "v": value},
            )
        audit_before = conn.execute(
            text(
                "SELECT count(*), md5(string_agg(encode(hash, 'hex'), '' ORDER BY id::text)) "
                "FROM audit_entry"
            )
        ).one()

    def _perms(conn: Connection, role: Any) -> list[str]:
        found = conn.execute(
            text("SELECT permission FROM team_role_permission WHERE role_id = :r"), {"r": role}
        ).scalars()
        return sorted(found)

    def _admin(conn: Connection) -> set[str]:
        found = conn.execute(
            text(
                "SELECT p.permission FROM team_role_permission p "
                "JOIN team_role r ON r.id = p.role_id JOIN team t ON t.id = r.team_id "
                "WHERE t.is_root AND r.key = 'admin'"
            )
        ).scalars()
        return set(found)

    def _stored(conn: Connection) -> dict[str, Any]:
        return {
            "state": conn.execute(
                text("SELECT config FROM state WHERE id = :i"), {"i": state}
            ).scalar_one(),
            "actions": conn.execute(
                text("SELECT actions FROM transition WHERE id = :i"), {"i": transition}
            ).scalar_one(),
            "snapshot": conn.execute(
                text("SELECT snapshot FROM config_revision WHERE id = :i"), {"i": revision}
            ).scalar_one(),
            "ui": {
                (r[0], r[1], r[2])
                for r in conn.execute(text("SELECT locale, key, value FROM ui_translation"))
            },
        }

    def _with_ref(value: Any, ref: str) -> Any:
        return json.loads(json.dumps(value).replace('"ref": "privacy.erase"', f'"ref": "{ref}"', 1))

    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        new = _stored(conn)
        assert _perms(conn, every) == sorted(new_keys | {"team.view"})
        assert _perms(conn, verify) == ["org.audit.view"]
        assert _perms(conn, stale) == ["team.view"]
        admin = _admin(conn)
        audit_after = conn.execute(
            text(
                "SELECT count(*), md5(string_agg(encode(hash, 'hex'), '' ORDER BY id::text)) "
                "FROM audit_entry"
            )
        ).one()
    assert "org.admin.staff.manage" in admin
    assert not admin & {"org.staff.absence.view", "org.staff.approve", "org.staff.manage"}
    assert not admin & old_keys
    new_recipient = {"kind": "permission", "ref": "org.privacy.erase"}
    assert new["state"] == {"tasks": [{"recipients": [new_recipient]}]}
    assert new["actions"] == [
        {"type": "notify", "templateKey": "x", "recipients": [new_recipient, other]}
    ]
    assert new["snapshot"] == _with_ref(snapshot, "org.privacy.erase")
    assert new["ui"] == {
        ("de", "admin.perm.org.finance.booking.manage", "Buchen DE"),
        ("de", "admin.perm.org.audit.view", "Lesen"),
        ("en", "admin.perm.org.audit.view", "Check"),
        ("de", "admin.teamPerm.team.vote.cast", "Stimme"),
        ("de", "keys.test.other", "bleibt"),
    }
    assert tuple(audit_after) == tuple(audit_before)

    command.downgrade(alembic_cfg, "2aeaa5a457ec")
    with engine.connect() as conn:
        old = _stored(conn)
        assert _perms(conn, every) == sorted(old_keys | {"team.view"})
        assert _perms(conn, verify) == ["audit.read", "audit.verify"]
        assert not _admin(conn) & (new_keys | {"org.admin.staff.manage"})
    assert old["state"] == {"tasks": [{"recipients": [recipient]}]}
    assert old["actions"] == notify
    assert old["snapshot"] == snapshot
    assert old["ui"] == {
        ("de", "admin.perm.budget.book", "Buchen DE"),
        ("de", "admin.perm.audit.read", "Lesen"),
        ("en", "admin.perm.audit.read", "Check"),
        ("de", "admin.teamPerm.vote.cast", "Stimme"),
        ("de", "keys.test.other", "bleibt"),
    }
    command.upgrade(alembic_cfg, "head")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM ui_translation"))
        conn.execute(text("DELETE FROM flow_version WHERE id = :f"), {"f": flow})
        conn.execute(text("DELETE FROM team WHERE id = :t"), {"t": team})


def test_team_model_keeps_the_rights_and_skips_what_cannot_move(
    alembic_cfg: Config, engine: Engine
) -> None:
    """7b2b903d54bd keeps the rights of the role ``member`` and passes each odd row of old data.

    The old global role ``member`` becomes the role ``member`` of the root team (spec
    003560, 003562, 003709), with its id and its permissions (without ``vote.cast``). It
    gets no membership and no OIDC mapping, because each active account holds it, and no
    role ``basis`` exists. An active account whose ``oidc_groups``
    is JSON ``null`` or a string does not stop the upgrade. Two equal bootstrap
    assignments give one membership, and a merged account gets none. A member mapping
    of a Gremium without the role ``member`` makes the role, so the mapping stays.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    tag = uuid.uuid4().hex[:8]
    with engine.begin() as conn:

        def one(sql: str, **params: object) -> uuid.UUID:
            return conn.execute(text(sql), params).scalar_one()

        member = one("SELECT id FROM role WHERE key = 'member'")
        conn.execute(
            text(
                "INSERT INTO role_permission (role_id, permission) VALUES "
                "(:r, 'budget.view'), (:r, 'vote.cast') ON CONFLICT DO NOTHING"
            ),
            {"r": member},
        )
        role = one("INSERT INTO role (key) VALUES (:k) RETURNING id", k=f"dup-{tag}")
        holder = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=f"held-{tag}")
        conn.execute(
            text("INSERT INTO role_assignment (principal_id, role_id) VALUES (:p, :r)"),
            {"p": holder, "r": member},
        )
        conn.execute(
            text("INSERT INTO group_mapping (oidc_group, role_id) VALUES (:g, :r)"),
            {"g": f"all-{tag}", "r": member},
        )
        conn.execute(
            text(
                "INSERT INTO principal (sub, active, oidc_groups) VALUES "
                "(:a, true, 'null'::jsonb), (:b, true, '\"one\"'::jsonb)"
            ),
            {"a": f"null-{tag}", "b": f"text-{tag}"},
        )
        twice = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=f"twice-{tag}")
        merged = one(
            "INSERT INTO principal (sub, merged_into, merged_at) VALUES (:s, :t, now()) "
            "RETURNING id",
            s=f"merged-{tag}",
            t=twice,
        )
        conn.execute(
            text(
                "INSERT INTO role_assignment (principal_id, role_id) "
                "VALUES (:p, :r), (:p, :r), (:m, :r)"
            ),
            {"p": twice, "m": merged, "r": role},
        )
        bare = one(
            "INSERT INTO gremium (name, slug) VALUES ('Ohne', :s) RETURNING id", s=f"ohne-{tag}"
        )
        conn.execute(
            text("INSERT INTO gremium_membership_mapping (gremium_id, oidc_group) VALUES (:g, :o)"),
            {"g": bare, "o": f"bare-{tag}"},
        )

    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.connect() as conn:
        member_perms = set(
            conn.execute(
                text("SELECT permission FROM team_role_permission WHERE role_id = :r"),
                {"r": member},
            ).scalars()
        )
        member_rows = conn.execute(
            text(
                "SELECT (SELECT count(*) FROM team_membership m WHERE m.role_id = :r), "
                "(SELECT count(*) FROM oidc_mapping o WHERE o.role_id = :r)"
            ),
            {"r": member},
        ).one()
        root_members = conn.execute(
            text(
                "SELECT r.id FROM team_role r JOIN team t ON t.id = r.team_id "
                "WHERE t.is_root AND r.key = 'member'"
            )
        ).scalars()
        root_member_ids = list(root_members)
        basis = conn.execute(text("SELECT count(*) FROM team_role WHERE key = 'basis'")).scalar()
        holders = conn.execute(
            text("SELECT principal_id, source FROM team_membership WHERE role_id = :r"),
            {"r": role},
        ).all()
        mapped = conn.execute(
            text(
                "SELECT r.key, r.team_id FROM oidc_mapping m JOIN team_role r ON r.id = m.role_id "
                "WHERE m.oidc_group = :o"
            ),
            {"o": f"bare-{tag}"},
        ).all()
    assert root_member_ids == [member]
    assert tuple(member_rows) == (0, 0)
    assert basis == 0
    assert "budget.view" in member_perms
    assert "vote.cast" not in member_perms
    assert [tuple(row) for row in holders] == [(twice, "bootstrap")]
    assert [tuple(row) for row in mapped] == [("member", bare)]


def test_team_model_makes_a_plain_oidc_mapping_from_each_group_mapping_of_a_gremium(
    alembic_cfg: Config, engine: Engine
) -> None:
    """7b2b903d54bd maps each group of a Gremium to its role (spec 003560, 003704).

    A role mapping gives its role and a member mapping the role ``member``. A mapping
    holds only its group and its role, also for a Gremium without a member group.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    tag = uuid.uuid4().hex[:8]
    groups = {name: f"{name}-{tag}" for name in ("m", "g1", "lone")}
    with engine.begin() as conn:

        def one(sql: str, **params: object) -> uuid.UUID:
            return conn.execute(text(sql), params).scalar_one()

        rat = one("INSERT INTO gremium (name, slug) VALUES ('Rat', :s) RETURNING id", s=f"r-{tag}")
        bare = one(
            "INSERT INTO gremium (name, slug) VALUES ('Ohne', :s) RETURNING id", s=f"o-{tag}"
        )
        roles = {
            key: one(
                "INSERT INTO gremium_role (gremium_id, key, permissions) "
                "VALUES (:g, :k, CAST(:p AS JSONB)) RETURNING id",
                g=gremium,
                k=key,
                p=json.dumps(perms),
            )
            for key, gremium, perms in (
                ("member", rat, ["vote.cast"]),
                ("vorstand", rat, ["session.manage", "vote.cast"]),
                ("allein", bare, ["vote.cast"]),
            )
        }
        conn.execute(
            text("INSERT INTO gremium_membership_mapping (gremium_id, oidc_group) VALUES (:g, :o)"),
            {"g": rat, "o": groups["m"]},
        )
        conn.execute(
            text(
                "INSERT INTO gremium_role_mapping (oidc_group, gremium_role_id) "
                "VALUES (:a, :v), (:c, :l)"
            ),
            {"a": groups["g1"], "v": roles["vorstand"], "c": groups["lone"], "l": roles["allein"]},
        )

    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        mappings = {
            tuple(row)
            for row in conn.execute(
                text("SELECT oidc_group, role_id FROM oidc_mapping WHERE oidc_group = ANY(:g)"),
                {"g": list(groups.values())},
            ).all()
        }
        columns = set(
            conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'oidc_mapping'"
                )
            ).scalars()
        )
    assert mappings == {
        (groups["m"], roles["member"]),
        (groups["g1"], roles["vorstand"]),
        (groups["lone"], roles["allein"]),
    }
    assert columns == {"id", "oidc_group", "role_id"}


def test_team_model_downgrade_keeps_a_used_root_team(alembic_cfg: Config, engine: Engine) -> None:
    """The downgrade of 7b2b903d54bd runs on a used root team and loses no row.

    A child team of the root team gets no parent (spec 003712). A root team with a board
    stays as a team of the old model, with the board and its card. A root team that no
    row uses goes.
    """
    _down(alembic_cfg, engine, "8c82b18747ce")
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    command.downgrade(alembic_cfg, "8c82b18747ce")
    with engine.connect() as conn:
        teams = conn.execute(
            text("SELECT count(*) FROM team WHERE gremium_id IS NULL")
        ).scalar_one()
    command.upgrade(alembic_cfg, _LAST_OLD_ROLE_TABLES)
    with engine.begin() as conn:

        def one(sql: str, **params: object) -> uuid.UUID:
            return conn.execute(text(sql), params).scalar_one()

        root = one("SELECT id FROM team WHERE is_root")
        child = one(
            "INSERT INTO team (name, parent_id, slug) VALUES ('Kind', :r, :s) RETURNING id",
            r=root,
            s=f"kind-{uuid.uuid4().hex[:8]}",
        )
        board = one(
            "INSERT INTO todo_board (name, kind, team_id) VALUES ('Wurzel', 'team', :t) "
            "RETURNING id",
            t=root,
        )
        who = one("INSERT INTO principal (sub) VALUES (:s) RETURNING id", s=f"w-{child}")
        column = one(
            "INSERT INTO todo_column (board_id, name, position, is_done) "
            "VALUES (:b, 'Offen', 0, true) RETURNING id",
            b=board,
        )
        card = one(
            "INSERT INTO todo_card (board_id, column_id, title, rank, created_by) "
            "VALUES (:b, :c, 'Karte', 'm', :w) RETURNING id",
            b=board,
            c=column,
            w=who,
        )
    command.downgrade(alembic_cfg, "8c82b18747ce")
    with engine.connect() as conn:
        parent = conn.execute(
            text("SELECT parent_id FROM team WHERE id = :c"), {"c": child}
        ).scalar_one()
        kept = conn.execute(
            text(
                "SELECT b.team_id FROM todo_card c JOIN todo_board b ON b.id = c.board_id "
                "WHERE c.id = :c"
            ),
            {"c": card},
        ).scalar_one()
        after = conn.execute(
            text("SELECT count(*) FROM team WHERE gremium_id IS NULL")
        ).scalar_one()
    assert parent is None
    assert kept == root
    assert after == teams + 2


def test_team_names_leave_the_data_of_an_admin_alone(alembic_cfg: Config, engine: Engine) -> None:
    """1c4971716c7c renames a name by its position, never the data of an admin.

    Spec 003703. A form field with the key ``gremium`` keeps its key, so the guard, the
    action and the option value that name it stay as they are, while the names of the
    platform next to them get their new names. The downgrade does the same. A link of a
    Gremium stands in the stored order of its ends after the rename, and back.
    """
    command.downgrade(alembic_cfg, "89ccf09d67b8")
    guard = {
        "all": [
            {"isInCommittee": True},
            {"compare": {"field": "data.gremium", "op": "eq", "value": "committee"}},
            {"roleIs": "gremium_chair"},
            {"hasField": "gremium"},
        ]
    }
    actions = [
        {"type": "assignBudgetFromField", "field": "gremium"},
        {"type": "assignBudgetFromMap", "field": "committee", "map": {"gremium": "x"}},
        {"type": "assignBudgetFromApplicantGremium"},
    ]
    field = {
        "key": "gremium",
        "type": "gremium_select",
        "options": [{"value": "committee", "label": {"de": "gremium"}}],
        "visibleIf": {"==": [{"var": "gremium"}, "committee"]},
    }
    snapshot = {"fields": [field], "layout": {"gremium": {"x": 1}}}
    with engine.begin() as conn:
        principal = conn.execute(
            text("INSERT INTO principal (sub) VALUES (:s) RETURNING id"),
            {"s": f"pos-{uuid.uuid4().hex[:8]}"},
        ).scalar_one()
        team = conn.execute(text("INSERT INTO team (name) VALUES ('P') RETURNING id")).scalar_one()
        flow = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (9003) RETURNING id")
        ).scalar_one()
        state = conn.execute(
            text("INSERT INTO state (flow_version_id, key) VALUES (:f, 'p1') RETURNING id"),
            {"f": flow},
        ).scalar_one()
        transition = conn.execute(
            text(
                "INSERT INTO transition (flow_version_id, from_state_id, to_state_id, guard, "
                "actions) VALUES (:f, :s, :s, CAST(:g AS jsonb), CAST(:a AS jsonb)) RETURNING id"
            ),
            {"f": flow, "s": state, "g": json.dumps(guard), "a": json.dumps(actions)},
        ).scalar_one()
        form = conn.execute(
            text(
                "INSERT INTO form_version (application_type_id, version) VALUES (:t, 1) "
                "RETURNING id"
            ),
            {"t": _new_type(conn)},
        ).scalar_one()
        form_field = conn.execute(
            text(
                "INSERT INTO form_field (form_version_id, key, type, options) VALUES "
                "(:f, 'gremium', 'select', CAST(:o AS jsonb)) RETURNING id"
            ),
            {"f": form, "o": json.dumps(field["options"])},
        ).scalar_one()
        revision = conn.execute(
            text(
                "INSERT INTO config_revision (entity_type, entity_id, version, snapshot) "
                "VALUES ('form', :e, 1, CAST(:s AS jsonb)) RETURNING id"
            ),
            {"e": f"pos-{uuid.uuid4()}", "s": json.dumps(snapshot)},
        ).scalar_one()
        protocol = {
            "texts": {"title": {"de": "gremium"}},
            "content": {"sections": [{"rows": [{"label": "gremium", "fact": "gremium"}]}]},
        }
        document_type, seeded = conn.execute(
            text("SELECT id, content FROM document_type WHERE kind = 'protocol' LIMIT 1")
        ).one()
        conn.execute(
            text("UPDATE document_type SET content = CAST(:c AS jsonb) WHERE id = :i"),
            {"c": json.dumps(protocol["content"]), "i": document_type},
        )
        type_revision = conn.execute(
            text(
                "INSERT INTO config_revision (entity_type, entity_id, version, snapshot) "
                "VALUES ('document_type', :e, 1, CAST(:s AS jsonb)) RETURNING id"
            ),
            {"e": f"doc-{uuid.uuid4()}", "s": json.dumps(protocol)},
        ).scalar_one()
        meeting_end = uuid.uuid4()
        conn.execute(
            text(
                "INSERT INTO link (a_kind, a_id, b_kind, b_id, created_by) VALUES "
                "('gremium', :t, 'meeting', :m, :p)"
            ),
            {"t": team, "m": meeting_end, "p": principal},
        )

    def _read(conn: Connection) -> dict[str, Any]:
        return {
            "guard": conn.execute(
                text("SELECT guard FROM transition WHERE id = :i"), {"i": transition}
            ).scalar_one(),
            "actions": conn.execute(
                text("SELECT actions FROM transition WHERE id = :i"), {"i": transition}
            ).scalar_one(),
            "field": tuple(
                conn.execute(
                    text("SELECT key, options FROM form_field WHERE id = :i"), {"i": form_field}
                ).one()
            ),
            "snapshot": conn.execute(
                text("SELECT snapshot FROM config_revision WHERE id = :i"), {"i": revision}
            ).scalar_one(),
            "link": tuple(
                conn.execute(
                    text("SELECT a_kind, a_id, b_kind, b_id FROM link WHERE :t IN (a_id, b_id)"),
                    {"t": team},
                ).one()
            ),
            "content": conn.execute(
                text("SELECT content FROM document_type WHERE id = :i"), {"i": document_type}
            ).scalar_one(),
            "protocol": conn.execute(
                text("SELECT snapshot FROM config_revision WHERE id = :i"), {"i": type_revision}
            ).scalar_one(),
        }

    command.upgrade(alembic_cfg, "head")
    with engine.connect() as conn:
        new = _read(conn)
    renamed = {"sections": [{"rows": [{"label": "gremium", "fact": "team"}]}]}
    assert new["content"] == renamed
    assert new["protocol"] == {**protocol, "content": renamed}
    assert new["guard"] == {"all": [{"isInTeam": True}, *guard["all"][1:]]}
    assert new["actions"] == [*actions[:2], {"type": "assignBudgetFromApplicantTeam"}]
    assert new["field"] == ("gremium", field["options"])
    assert new["snapshot"] == {
        "fields": [{**field, "type": "team_select"}],
        "layout": snapshot["layout"],
    }
    assert new["link"] == ("meeting", meeting_end, "team", team)

    command.downgrade(alembic_cfg, "89ccf09d67b8")
    with engine.connect() as conn:
        old = _read(conn)
    assert old["guard"] == guard
    assert old["actions"] == actions
    assert old["snapshot"] == snapshot
    assert old["content"] == protocol["content"]
    assert old["protocol"] == protocol
    assert old["link"] == ("gremium", team, "meeting", meeting_end)
    command.upgrade(alembic_cfg, "head")
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE document_type SET content = CAST(:c AS jsonb) WHERE id = :i"),
            {"c": None if seeded is None else json.dumps(seeded), "i": document_type},
        )
        conn.execute(text("DELETE FROM link WHERE :t IN (a_id, b_id)"), {"t": team})
        conn.execute(text("DELETE FROM flow_version WHERE id = :f"), {"f": flow})
        conn.execute(text("DELETE FROM form_version WHERE id = :f"), {"f": form})
        conn.execute(text("DELETE FROM team WHERE id = :t"), {"t": team})


def test_recipients_by_a_joined_or_split_key_get_the_keys_of_today(
    alembic_cfg: Config, engine: Engine
) -> None:
    """c7a7f5dba373 gives a recipient with a key of before the team model its new keys.

    Spec 003562, 003596. The team model split ``privacy.manage`` into three keys and
    joined ``admin.gremien`` into one; a role holds the new keys. A recipient of the
    kind ``permission`` that still names the old key gets one recipient per new key,
    each once, so that its mail still has a reader.
    """
    command.downgrade(alembic_cfg, "2aeaa5a457ec")

    def _to(ref: str) -> dict[str, str]:
        return {"kind": "permission", "ref": ref}

    recipients = [_to("privacy.manage"), _to("admin.gremien"), _to("privacy.erase")]
    with engine.begin() as conn:
        flow = conn.execute(
            text("INSERT INTO flow_version (version) VALUES (9004) RETURNING id")
        ).scalar_one()
        state = conn.execute(
            text(
                "INSERT INTO state (flow_version_id, key, config) VALUES "
                "(:f, 'r1', CAST(:c AS jsonb)) RETURNING id"
            ),
            {"f": flow, "c": json.dumps({"tasks": [{"recipients": recipients}]})},
        ).scalar_one()
    command.upgrade(alembic_cfg, "head")
    with engine.begin() as conn:
        config = conn.execute(
            text("SELECT config FROM state WHERE id = :i"), {"i": state}
        ).scalar_one()
        conn.execute(text("DELETE FROM flow_version WHERE id = :f"), {"f": flow})
    names = dict(_KEY_NAMES)
    assert config == {
        "tasks": [
            {
                "recipients": [
                    _to(names["privacy.erase"]),
                    _to(names["privacy.export"]),
                    _to(names["admin.privacy"]),
                    _to(names["admin.teams"]),
                ]
            }
        ]
    }
