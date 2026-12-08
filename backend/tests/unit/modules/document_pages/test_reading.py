"""The source of an address of the platform (spec 003308)."""

from __future__ import annotations

import uuid

from app.modules.document_pages.reading import source_of_uri
from tests.unit.modules.document_store.test_signing import _settings

_ID = uuid.UUID("7f3c2a10-0000-4000-8000-000000000001")


def test_an_address_of_the_platform_names_its_element() -> None:
    settings = _settings(public_base_url="https://wf.example.org")
    assert source_of_uri(f"https://wf.example.org/applications/{_ID}", settings) == (
        "application",
        _ID,
    )
    assert source_of_uri(f"https://wf.example.org/orders/{_ID}/", settings) == ("order", _ID)
    assert source_of_uri(f"https://wf.example.org/events?id={_ID}", settings) == ("event", _ID)
    assert source_of_uri(f"https://wf.example.org/todos?card={_ID}", settings) == ("todo", _ID)


def test_another_address_names_nothing() -> None:
    settings = _settings(public_base_url="https://wf.example.org")
    assert source_of_uri(f"https://other.example.org/applications/{_ID}", settings) is None
    assert source_of_uri("https://wf.example.org/applications/not-an-id", settings) is None
    assert source_of_uri("https://wf.example.org/events", settings) is None
    assert source_of_uri("https://wf.example.org/events?id=xyz", settings) is None
    assert source_of_uri("https://wf.example.org/unknown/x", settings) is None
