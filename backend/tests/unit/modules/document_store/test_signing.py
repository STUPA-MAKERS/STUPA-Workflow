"""The signature of a dataset and the key from the environment.

(spec 003299) a wrong seed stops the settings; the documents need the service, the key and
its name. (spec 003301) the public key checks a signature of the platform. (spec 003306)
the signature signs ``data`` in the canonical form of RFC 8785.
"""

from __future__ import annotations

import base64

import pytest
from pydantic import ValidationError

from app.modules.document_store.signing import canonical, public_key, sign_data, verify
from app.settings import Settings

_SEED = base64.b64encode(bytes(range(32))).decode()


def _settings(**values: object) -> Settings:
    base: dict[str, object] = {
        "database_url": "postgresql+asyncpg://x:y@localhost/z",
        "session_secret": "x" * 32,
        "magic_link_secret": "y" * 32,
        "secrets_key": base64.b64encode(b"k" * 32).decode(),
        "environment": "development",
    }
    return Settings.model_validate({**base, **values})


def test_a_seed_of_31_bytes_stops_the_settings() -> None:
    with pytest.raises(ValidationError, match="32 bytes"):
        _settings(document_signing_key=base64.b64encode(b"x" * 31).decode())
    with pytest.raises(ValidationError, match="not base64"):
        _settings(document_signing_key="not base64!")


def test_the_documents_need_all_three_values() -> None:
    assert not _settings().documents_configured
    assert not _settings(document_service_url="http://docs:8080").documents_configured
    full = _settings(
        document_service_url="http://docs:8080",
        document_signing_key=_SEED,
        document_signing_key_name="workflow-2026",
    )
    assert full.documents_configured


def test_the_public_key_checks_a_signature_and_holds_no_private_key() -> None:
    settings = _settings(document_signing_key=_SEED, document_signing_key_name="wf")
    data = {"place": "Reutlingen", "date": "2026-12-07", "count": 3}
    signature = sign_data(data, settings)
    assert (signature["algorithm"], signature["key"]) == ("Ed25519", "wf")
    key = public_key(settings)
    assert len(base64.b64decode(key)) == 32
    assert _SEED not in key
    assert verify(data, signature["value"], key)
    assert not verify({**data, "count": 4}, signature["value"], key)
    assert not verify(data, "AAAA", key)


def test_the_canonical_form_sorts_the_keys() -> None:
    assert canonical({"b": 1, "a": [1.0, "ä"]}) == '{"a":[1,"ä"],"b":1}'.encode()


def test_a_sign_without_a_key_fails() -> None:
    with pytest.raises(RuntimeError):
        sign_data({}, _settings())
