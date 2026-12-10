"""The check and the normal form of a linked web address (spec 003391, 003392).

A linked address is ``https`` on port 443, without a user name, a password or a
fragment, and its host is a DNS name that an entry of the list of the page
``Link-Hosts`` allows. The normal form has the host in lower case and in punycode,
without a dot at its end and without the port 443. The path and the query stay as the
person gave them.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from urllib.parse import urlsplit, urlunsplit

#: The longest address (spec 003391).
MAX_URL = 2000
#: The prefix of an entry that allows the subdomains of a host (spec 003392).
WILDCARD = "*."
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_CONTROL = re.compile(r"[\x00-\x20\x7f]")


class AddressError(ValueError):
    """A refused address; ``code`` is the problem code of the answer."""

    def __init__(self, code: str) -> None:
        """Keep the problem code."""
        super().__init__(code)
        self.code = code


def _ascii_host(host: str) -> str | None:
    """The host in lower case and punycode, or None for a host that is no DNS name."""
    name = host.rstrip(".").lower()
    if not name:
        return None
    try:
        ascii_name = name.encode("idna").decode("ascii")
    except UnicodeError:
        return None
    labels = ascii_name.split(".")
    if len(ascii_name) > 253 or len(labels) < 2 or not all(_LABEL.match(x) for x in labels):
        return None
    if labels[-1].isdigit():
        return None
    return ascii_name


def _is_ip(host: str) -> bool:
    text = host.strip("[]")
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def host_entry(raw: str) -> str | None:
    """The normal form of an entry of the list, or None for an entry that is no host.

    An entry is a host name or a host name after ``*.`` (spec 003392, 003394).
    """
    text = raw.strip()
    wildcard = text.startswith(WILDCARD)
    name = text[len(WILDCARD) :] if wildcard else text
    if not name or _CONTROL.search(name) or any(c in name for c in "/:@?#[]*"):
        return None
    if _is_ip(name):
        return None
    ascii_name = _ascii_host(name)
    if ascii_name is None:
        return None
    return f"{WILDCARD}{ascii_name}" if wildcard else ascii_name


def host_allowed(host: str, entries: Iterable[str]) -> bool:
    """Tell if an entry of the list allows the host (spec 003392).

    ``example.org`` allows only ``example.org``. ``*.example.org`` allows each host that
    ends in ``.example.org``, but not ``example.org`` itself.
    """
    for entry in entries:
        if entry.startswith(WILDCARD):
            if host.endswith("." + entry[len(WILDCARD) :]):
                return True
        elif host == entry:
            return True
    return False


def normal_address(raw: str) -> tuple[str, str]:
    """The normal form of an address and its host, without the check of the list.

    Raises:
        AddressError: ``link_url_invalid`` for an address that (spec 003391) refuses.
    """
    text = raw.strip()
    if not text or len(text) > MAX_URL or _CONTROL.search(text):
        raise AddressError("link_url_invalid")
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as exc:
        raise AddressError("link_url_invalid") from exc
    if parts.scheme.lower() != "https" or parts.username is not None or parts.password:
        raise AddressError("link_url_invalid")
    if "@" in parts.netloc or port not in (None, 443):
        raise AddressError("link_url_invalid")
    host = parts.hostname or ""
    if _is_ip(host):
        raise AddressError("link_url_invalid")
    ascii_host = _ascii_host(host)
    if ascii_host is None:
        raise AddressError("link_url_invalid")
    path = parts.path or "/"
    url = urlunsplit(("https", ascii_host, path, parts.query, ""))
    if len(url) > MAX_URL:
        raise AddressError("link_url_invalid")
    return url, ascii_host


def checked_address(raw: str, entries: Iterable[str]) -> tuple[str, str]:
    """The normal form of an address and its host, checked against the list.

    Raises:
        AddressError: ``link_url_invalid`` or ``link_url_host_not_allowed``.
    """
    url, host = normal_address(raw)
    if not host_allowed(host, entries):
        raise AddressError("link_url_host_not_allowed")
    return url, host


def shown_address(url: str) -> str:
    """The address without ``https://``, for an end without a title (spec 003390)."""
    text = url.removeprefix("https://")
    return text[:-1] if text.endswith("/") and text.count("/") == 1 else text
