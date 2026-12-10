"""The signature fields of the protocol (spec 003350)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.modules.document_pages.schemas import ProtocolContent, ProtocolSignature


def test_the_signers_are_keepers_chair_and_none() -> None:
    for signer in ("keepers", "chair", "none"):
        assert ProtocolSignature.model_validate({"role": "R", "signer": signer}).signer == signer
    with pytest.raises(ValidationError):
        ProtocolSignature.model_validate({"role": "R", "signer": "role"})


def test_at_most_six_signature_fields() -> None:
    with pytest.raises(ValidationError):
        ProtocolContent.model_validate({"signatures": [{"role": "R"}] * 7})
