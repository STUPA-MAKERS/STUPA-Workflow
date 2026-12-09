"""A signature field of the protocol with the signer ``role`` needs a role key (spec 003350)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.modules.document_pages.schemas import ProtocolContent, ProtocolSignature


def test_a_role_signer_needs_a_role_key() -> None:
    with pytest.raises(ValidationError):
        ProtocolSignature.model_validate({"role": "Vorsitz", "signer": "role"})
    field = ProtocolSignature.model_validate(
        {"role": "Vorsitz", "signer": "role", "roleKey": "chair"}
    )
    assert field.model_dump(mode="json", exclude_none=True)["role_key"] == "chair"


def test_at_most_six_signature_fields() -> None:
    with pytest.raises(ValidationError):
        ProtocolContent.model_validate({"signatures": [{"role": "R"}] * 7})
