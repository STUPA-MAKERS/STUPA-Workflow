"""Integration: the secrets of the integrations rest sealed (spec 002810).

The first test writes each secret through the ORM and reads the raw column. The second test
goes back before the migration ``80d82c7f078d``, stores plain rows, upgrades and expects
sealed rows that open to the old values.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.modules.auth.models import Principal
from app.modules.notifications.push_models import PushVapidKey
from app.modules.paperless.models import PaperlessSettings
from app.modules.webhooks.models import Webhook
from app.shared.sealed import is_sealed

pytestmark = pytest.mark.integration

_BEFORE = "e0dd72d776c9"
_TOKEN = "kalender-token-0123456789"


def _clean(eng: Engine) -> None:
    with eng.begin() as conn:
        for table in ("webhook", "push_vapid_key", "paperless_settings"):
            conn.execute(text(f"DELETE FROM {table}"))
        conn.execute(text("DELETE FROM principal WHERE sub LIKE 'sealed-%'"))


@pytest.fixture
def eng(engine: Engine) -> Iterator[Engine]:
    _clean(engine)
    try:
        yield engine
    finally:
        _clean(engine)


def _raw(eng: Engine) -> dict[str, str]:
    with eng.connect() as conn:
        return {
            "paperless": conn.execute(text("SELECT token FROM paperless_settings")).scalar_one(),
            "vapid": conn.execute(text("SELECT private_pem FROM push_vapid_key")).scalar_one(),
            "calendar": conn.execute(
                text("SELECT calendar_token FROM principal WHERE sub LIKE 'sealed-%'")
            ).scalar_one(),
            "webhook": conn.execute(text("SELECT secret::text FROM webhook")).scalar_one(),
        }


def _opened(eng: Engine) -> dict[str, object]:
    with Session(eng) as s:
        person = s.execute(select(Principal).where(Principal.sub.like("sealed-%"))).scalar_one()
        return {
            "paperless": s.execute(select(PaperlessSettings.token)).scalar_one(),
            "vapid": s.execute(select(PushVapidKey.private_pem)).scalar_one(),
            "calendar": person.calendar_token,
            "calendar_hash": person.calendar_token_hash,
            "webhook": s.execute(select(Webhook.secret)).scalar_one(),
        }


_PLAIN = {
    "paperless": "paperless-token",
    "vapid": "-----BEGIN PRIVATE KEY-----x",
    "calendar": _TOKEN,
    "calendar_hash": hashlib.sha256(_TOKEN.encode()).hexdigest(),
    "webhook": b"webhook-secret-bytes",
}


def test_each_secret_rests_sealed(eng: Engine) -> None:
    with Session(eng) as s:
        s.add_all(
            [
                PaperlessSettings(id=1, base_url="https://p.example.org", token="paperless-token"),
                PushVapidKey(id=1, private_pem="-----BEGIN PRIVATE KEY-----x", public_key="pub"),
                Principal(sub=f"sealed-{uuid.uuid4()}", calendar_token=_TOKEN),
                Webhook(name="w", url="https://h.example.org", secret=b"webhook-secret-bytes"),
            ]
        )
        s.commit()

    raw = _raw(eng)
    assert all(is_sealed(value) for value in raw.values())
    assert not any("token" in v or "secret" in v for v in raw.values())
    assert _opened(eng) == _PLAIN


def test_the_migration_seals_plain_rows(eng: Engine, alembic_cfg: Config) -> None:
    command.downgrade(alembic_cfg, _BEFORE)
    try:
        with eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO paperless_settings (id, base_url, token) "
                    "VALUES (1, 'https://p.example.org', 'paperless-token')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO push_vapid_key (id, private_pem, public_key) "
                    "VALUES (1, '-----BEGIN PRIVATE KEY-----x', 'pub')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO principal (id, sub, calendar_token) "
                    "VALUES (gen_random_uuid(), 'sealed-old', :t)"
                ),
                {"t": _TOKEN},
            )
            conn.execute(
                text(
                    "INSERT INTO webhook (id, name, url, secret) VALUES "
                    "(gen_random_uuid(), 'w', 'https://h.example.org', :s)"
                ),
                {"s": b"webhook-secret-bytes"},
            )
    finally:
        command.upgrade(alembic_cfg, "head")

    assert all(is_sealed(value) for value in _raw(eng).values())
    assert _opened(eng) == _PLAIN
