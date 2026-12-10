"""The Ed25519 signature of a dataset (spec 003306) and its public key (spec 003301).

The signer signs the bytes of ``data`` in the canonical form of RFC 8785 (rule 000029 of
STUPA-MAKERS/templates). The private seed comes from ``DOCUMENT_SIGNING_KEY`` and never
leaves this module; the public key and the name of the key are public.
"""

from __future__ import annotations

import base64
from typing import Any

import rfc8785
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.settings import Settings, decode_signing_seed

#: The only algorithm of a signature (rule 000029 of STUPA-MAKERS/templates).
ALGORITHM = "Ed25519"


def _private_key(settings: Settings) -> Ed25519PrivateKey:
    if not settings.document_signing_key:
        raise RuntimeError("DOCUMENT_SIGNING_KEY is not set.")
    return Ed25519PrivateKey.from_private_bytes(decode_signing_seed(settings.document_signing_key))


def canonical(data: Any) -> bytes:  # noqa: ANN401 - any JSON value
    """Return the bytes of ``data`` in the canonical form of RFC 8785."""
    return rfc8785.dumps(data)


def sign_data(data: Any, settings: Settings) -> dict[str, str]:  # noqa: ANN401 - any JSON value
    """Sign ``data`` and return the ``signature`` object of the dataset (spec 003306)."""
    value = _private_key(settings).sign(canonical(data))
    return {
        "algorithm": ALGORITHM,
        "key": settings.document_signing_key_name or "",
        "value": base64.b64encode(value).decode("ascii"),
    }


def public_key(settings: Settings) -> str:
    """Return the raw public key of 32 bytes in Base64 (spec 003301)."""
    raw = _private_key(settings).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def verify(data: Any, signature: str, key: str) -> bool:  # noqa: ANN401 - any JSON value
    """Tell if ``signature`` (Base64) signs ``data`` under the public ``key`` (Base64)."""
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
            base64.b64decode(signature), canonical(data)
        )
    except (InvalidSignature, ValueError):
        return False
    return True
