"""Unit tests of the list of allowed clouds (spec 003252)."""

from __future__ import annotations

import json

import pytest

from app.modules.nextcloud.clouds import CloudConfigError, parse_clouds

_ENTRY = {
    "key": "stupa",
    "name": "StuPa-Cloud",
    "url": "https://cloud.example.org/",
    "clientId": "cid",
    "clientSecret": "very-secret",
}


def _with(**change: object) -> str:
    return json.dumps([{**_ENTRY, **change}])


def test_an_empty_setting_has_no_cloud() -> None:
    assert parse_clouds("") == ()
    assert parse_clouds("  ") == ()


def test_a_list_with_two_clouds_keeps_the_order_and_drops_the_end_slash() -> None:
    text = json.dumps([_ENTRY, {**_ENTRY, "key": "fsi", "url": "https://fsi.example.org"}])
    first, second = parse_clouds(text)
    assert (first.key, first.url, first.client_secret) == (
        "stupa",
        "https://cloud.example.org",
        "very-secret",
    )
    assert second.key == "fsi"
    assert first.file_url(42) == "https://cloud.example.org/f/42"


@pytest.mark.parametrize(
    "text",
    [
        "no json",
        json.dumps({"key": "x"}),
        json.dumps(["x"]),
        _with(url="http://cloud.example.org"),
        _with(url="https://cloud.example.org/nextcloud"),
        _with(url="https://user@cloud.example.org"),
        _with(url="https://cloud.example.org?x=1"),
        _with(key="Not A Key"),
        _with(clientId=""),
        json.dumps([_ENTRY, _ENTRY]),
    ],
)
def test_a_wrong_setting_is_refused_without_the_secret(text: str) -> None:
    with pytest.raises(CloudConfigError) as caught:
        parse_clouds(text)
    assert "very-secret" not in str(caught.value)
