"""The check and the normal form of a linked web address (spec 003391, 003392)."""

from __future__ import annotations

import pytest

from app.modules.web_links.address import (
    AddressError,
    checked_address,
    host_allowed,
    host_entry,
    normal_address,
    shown_address,
)


def test_the_normal_form_drops_case_dot_port_and_fragment() -> None:
    """(spec 003391): host in lower case, no dot at the end, no 443, no fragment."""
    assert normal_address("https://Example.ORG.:443/a?b#c") == (
        "https://example.org/a?b",
        "example.org",
    )
    assert normal_address("https://bücher.de/x") == (
        "https://xn--bcher-kva.de/x",
        "xn--bcher-kva.de",
    )


@pytest.mark.parametrize(
    "raw",
    [
        "http://example.org/",
        "https://user@example.org/",
        "https://user:pw@example.org/",
        "https://example.org:8443/",
        "https://10.0.0.1/",
        "https://[::1]/",
        "https://localhost/",
        "ftp://example.org/",
        "https://exa mple.org/",
        "https://example.org/" + "a" * 2000,
        "",
    ],
)
def test_a_wrong_address_is_refused(raw: str) -> None:
    """(spec 003391): scheme, user, port, IP, length and control characters."""
    with pytest.raises(AddressError) as caught:
        normal_address(raw)
    assert caught.value.code == "link_url_invalid"


def test_a_host_outside_the_list_has_its_own_code() -> None:
    """(spec 003391): the host must be in the list."""
    with pytest.raises(AddressError) as caught:
        checked_address("https://evil.net/", ["example.org"])
    assert caught.value.code == "link_url_host_not_allowed"
    assert checked_address("https://www.example.org/x", ["*.example.org"])[1] == "www.example.org"


def test_an_entry_matches_exactly_and_the_wildcard_matches_subdomains() -> None:
    """(spec 003392): `example.org` exactly, `*.example.org` each subdomain but not itself."""
    assert host_allowed("example.org", ["example.org"])
    assert not host_allowed("www.example.org", ["example.org"])
    assert not host_allowed("badexample.org", ["example.org", "*.example.org"])
    assert host_allowed("a.b.example.org", ["*.example.org"])
    assert not host_allowed("example.org", ["*.example.org"])
    assert not host_allowed("example.org.evil.net", ["*.example.org"])


@pytest.mark.parametrize(
    ("raw", "entry"),
    [
        ("Example.org", "example.org"),
        ("*.Example.org.", "*.example.org"),
        ("bücher.de", "xn--bcher-kva.de"),
        ("https://example.org", None),
        ("example.org/path", None),
        ("example.org:443", None),
        ("10.0.0.1", None),
        ("localhost", None),
        ("*.*.example.org", None),
        ("", None),
    ],
)
def test_an_entry_is_a_host_name(raw: str, entry: str | None) -> None:
    """(spec 003392, 003394): an entry is a host name, or a host name after `*.`."""
    assert host_entry(raw) == entry


def test_the_shown_address_has_no_scheme() -> None:
    """(spec 003390): an end without a title shows the address without `https://`."""
    assert shown_address("https://example.org/") == "example.org"
    assert shown_address("https://example.org/a/") == "example.org/a/"
