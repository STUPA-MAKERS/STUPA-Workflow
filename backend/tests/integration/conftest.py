"""Integration fixtures: a real Postgres 16 from testcontainers plus an Alembic upgrade.

The tests skip when no Docker runtime is reachable, for example on a local machine
without Docker. The CI integration stage runs Docker, so the tests run there.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, text


def _make_alembic_config(async_url: str) -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("script_location", "migrations")
    cfg.set_main_option("sqlalchemy.url", async_url)
    return cfg


@pytest.fixture(scope="session")
def _pg_urls() -> Iterator[tuple[str, str]]:
    """Start a Postgres 16 container.

    The fixture skips the test when no Docker runtime is available.

    Yields:
        The sync URL first and the async URL second.
    """
    try:
        from testcontainers.postgres import PostgresContainer
    except ImportError:  # pragma: no cover
        pytest.skip("testcontainers nicht installiert")

    try:
        # The test database is thrown away after the run, so it needs no
        # durability. Each test truncates the data tables twice, and with fsync on
        # every TRUNCATE waits for the disk, which makes the suite about four times
        # slower.
        container = PostgresContainer("postgres:16-alpine", driver="psycopg").with_command(
            "postgres -c fsync=off -c synchronous_commit=off -c full_page_writes=off"
        )
        container.start()
    except Exception as exc:  # pragma: no cover - Umgebung ohne Docker
        pytest.skip(f"keine Docker-Runtime: {exc}")

    sync_url = container.get_connection_url()
    async_url = sync_url.replace("postgresql+psycopg://", "postgresql+asyncpg://")
    try:
        yield sync_url, async_url
    finally:
        container.stop()


@pytest.fixture(scope="session")
def migrated(_pg_urls: tuple[str, str]) -> tuple[str, str]:
    """Migrate the schema to `head`.

    The upgrade is idempotent.

    Returns:
        The sync URL first and the async URL second.
    """
    sync_url, async_url = _pg_urls
    command.upgrade(_make_alembic_config(async_url), "head")
    return sync_url, async_url


@pytest.fixture(autouse=True)
def _no_mail_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the arq pool in the app lifespan.

    The test stack has no Redis at the configured URL, so each app start waits for
    the full open timeout (5 s) before the lifespan falls back to no pool, and every
    test that opens a `TestClient` waits again. The stub gives the same result, no
    pool, at once.
    """

    async def _none(_redis_url: str) -> None:
        return None

    monkeypatch.setattr("app.main.create_mail_pool", _none)


@pytest.fixture(autouse=True)
def _document_type_per_application_type() -> Iterator[None]:
    """Give each Antragsart that a test inserts its document type (spec 003368).

    The admin service makes the type with the Antragsart, and the migration made it for
    the existing ones. A test inserts its Antragsart directly, so this hook does the same.
    """
    from sqlalchemy import event

    from app.modules.application_types.models import ApplicationType

    def _made(_mapper: object, connection: Connection, target: ApplicationType) -> None:
        connection.execute(
            text(
                "INSERT INTO document_type (kind, application_type_id) "
                "VALUES ('application', :id) ON CONFLICT DO NOTHING"
            ),
            {"id": target.id},
        )
        seed_document_types(connection)

    event.listen(ApplicationType, "after_insert", _made)
    try:
        yield
    finally:
        event.remove(ApplicationType, "after_insert", _made)


@pytest.fixture
def alembic_cfg(migrated: tuple[str, str]) -> Config:
    return _make_alembic_config(migrated[1])


@pytest.fixture
def engine(migrated: tuple[str, str]) -> Iterator[Engine]:
    """Give a sync psycopg engine for assertions and inserts.

    The fixture clears the test data before and after each test.
    """
    eng = create_engine(migrated[0])
    _truncate(eng)
    try:
        yield eng
    finally:
        _truncate(eng)
        eng.dispose()


#: Tables that the ``engine`` fixture truncates after each test. The meeting and vote
#: tables are listed, because the ``application`` CASCADE does not reach them, and they
#: would leak between tests (``uq_flow_version_version``, vote or ballot collisions);
#: their CASCADE clears the children. The single-row settings fall back to the defaults
#: after the truncate, so a changed setting does not leak. ``attachment_draft_token``,
#: ``email_login_link`` and ``audit_verification`` have no FK that a CASCADE follows.
#: ``todo_board`` clears its child rows by CASCADE; a test creates the boards it needs
#: (``ensure_team_board``, ``GET /todos/boards``).
_DATA_TABLES = (
    "applicant",
    "application",
    "state",
    "transition",
    "flow_version",
    "form_field",
    "form_version",
    "application_type",
    "meeting",
    "vote",
    "protocol",
    "task_reminder_log",
    "guest_application_settings",
    "meeting_settings",
    "login_settings",
    "attachment_draft_token",
    "email_login_link",
    "audit_verification",
    "todo_board",
    "ui_language",
    "ui_translation",
    "pdf_asset",
    "paperless_settings",
    "paperless_document",
    "staff_employment",
    "staff_absence_kind",
    "staff_free_day",
    "staff_settings",
)


@pytest.fixture
def plain_member(engine: Engine) -> Iterator[None]:
    """Take the permissions of the role ``member`` of the root team away for one test.

    The seed gives the old role ``member`` the read of each Antrag, and the migration of
    the team model keeps it on the role ``member`` of the root team, which each account
    holds (spec 003709, 003562). A test of a person without this read asks for this
    fixture; the rows come back after the test.
    """
    member = (
        "SELECT r.id FROM team_role r JOIN team t ON t.id = r.team_id "
        "WHERE t.is_root AND r.key = 'member'"
    )
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "DELETE FROM team_role_permission WHERE role_id IN "
                f"({member}) RETURNING role_id, permission"
            )
        ).all()
    yield
    with engine.begin() as conn:
        for role_id, permission in rows:
            conn.execute(
                text(
                    "INSERT INTO team_role_permission (role_id, permission) VALUES (:r, :p) "
                    "ON CONFLICT DO NOTHING"
                ),
                {"r": role_id, "p": permission},
            )


def clear_privacy_tables(eng: Engine) -> None:
    """Clear the privacy and auth base tables for test isolation of the DSGVO suite.

    The `engine` fixture clears only the application and flow tables. Without this
    helper, `principal`, `auth_session`, `erasure_request` and `privacy_settings` stay
    for the whole session and leak between tests. One example is a login subject that
    keeps the mail address of an applicant. This helper restores the clean start state.
    A trigger protects `audit_entry`, so the `engine` fixture clears it separately.
    """
    with eng.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE erasure_request, auth_session, principal, privacy_settings "
                "RESTART IDENTITY CASCADE"
            )
        )


def _truncate(eng: Engine) -> None:
    """Truncate the data tables and the audit log.

    A trigger keeps ``audit_entry`` append-only, also against TRUNCATE. This maintenance
    transaction is the only place that bypasses it, because ``session_replication_role =
    replica`` turns off the user triggers; the trigger itself stays. A separate test proves
    that normal operation rejects the write. A migration test can end below the head, so
    only the tables that exist are truncated.
    """
    with eng.begin() as conn:
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        conn.execute(text("TRUNCATE audit_entry RESTART IDENTITY"))
        conn.execute(text("SET LOCAL session_replication_role = origin"))
        present = [
            table
            for table in _DATA_TABLES
            if conn.execute(text("SELECT to_regclass(:t)"), {"t": table}).scalar() is not None
        ]
        conn.execute(text("TRUNCATE " + ", ".join(present) + " RESTART IDENTITY CASCADE"))
        seed_document_types(conn)


def seed_document_types(conn: Connection) -> None:
    """Make the document types of the protocol and of the plan, as the migration does.

    The truncate of ``application_type`` cascades to ``document_type``, and each render of
    a protocol or a plan needs its type with revision 1 (spec 003368, 003369).
    """
    conn.execute(
        text(
            "INSERT INTO document_type (kind) SELECT k FROM (VALUES ('protocol'), ('plan'), "
            "('staff_request'), ('staff_month')) v(k) "
            "WHERE NOT EXISTS (SELECT 1 FROM document_type t WHERE t.kind = v.k) "
            "AND (v.k NOT LIKE 'staff_%' OR EXISTS (SELECT 1 FROM pg_constraint c "
            "WHERE c.conname = 'ck_document_type_kind' "
            "AND pg_get_constraintdef(c.oid) LIKE '%staff_request%'))"
        )
    )
    conn.execute(
        text(
            "INSERT INTO config_revision (id, entity_type, entity_id, version, snapshot) "
            "SELECT gen_random_uuid(), 'document_type', t.id::text, 1, "
            "jsonb_build_object('kind', t.kind, 'key', t.key, 'edition', t.edition, "
            "'title', t.title, 'content', t.content) FROM document_type t "
            "WHERE NOT EXISTS (SELECT 1 FROM config_revision c "
            "WHERE c.entity_type = 'document_type' AND c.entity_id = t.id::text)"
        )
    )
    conn.execute(
        text(
            "UPDATE document_type t SET revision_id = c.id FROM config_revision c "
            "WHERE t.revision_id IS NULL AND c.entity_type = 'document_type' "
            "AND c.entity_id = t.id::text AND c.version = 1"
        )
    )
