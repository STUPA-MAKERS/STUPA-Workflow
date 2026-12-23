"""Fixtures of the live-vote unit tests."""

from __future__ import annotations

import pytest

from tests._support.livevote_fakes import keep_rights


@pytest.fixture(autouse=True)
def _same_rights(monkeypatch: pytest.MonkeyPatch) -> None:
    """The socket keeps the principal of its handshake; the fakes hold no account."""
    keep_rights(monkeypatch)
