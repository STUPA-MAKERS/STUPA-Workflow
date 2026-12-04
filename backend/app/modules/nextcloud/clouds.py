"""The Nextcloud instances of the deploy setting `NEXTCLOUD_CLOUDS` (spec 003252).

The setting is a JSON list. Each entry names the key of the cloud, its name, its `https`
address and the OAuth2 client that an admin of that Nextcloud made for the platform. The
list is the whole guard against a call to another host: the client calls only these
addresses and follows no redirect.

A wrong entry stops the start of the API (`CloudConfigError`). Its message names the
place of the entry and its key, never the text of the entry, because that text holds the
secret of the client.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

from app.settings import Settings, get_settings

_KEY = re.compile(r"^[a-z0-9-]{1,40}$")
_FIELDS = ("key", "name", "url", "clientId", "clientSecret")


class CloudConfigError(ValueError):
    """An entry of `NEXTCLOUD_CLOUDS` is wrong. The message holds no secret."""


@dataclass(frozen=True, slots=True)
class Cloud:
    """One allowed Nextcloud instance with the OAuth2 client of the platform in it."""

    key: str
    name: str
    url: str
    client_id: str
    client_secret: str

    def file_url(self, file_id: int) -> str:
        """The address that opens a file in Nextcloud (spec 003260)."""
        return f"{self.url}/f/{file_id}"


def _base_url(raw: str) -> str | None:
    """The address without its end slash, or None for an address that is not a base."""
    url = raw.strip().rstrip("/")
    parts = urlsplit(url)
    ok = (
        parts.scheme == "https"
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
        and not parts.query
        and not parts.fragment
        and not parts.path
    )
    return url if ok else None


def _entry(index: int, raw: object) -> Cloud:
    """Read one entry of the list.

    Raises:
        CloudConfigError: The entry misses a field, has a wrong key or a wrong address.
    """
    if not isinstance(raw, dict):
        raise CloudConfigError(f"NEXTCLOUD_CLOUDS[{index}] is not an object")
    missing = [f for f in _FIELDS if not isinstance(raw.get(f), str) or not raw.get(f)]
    key = raw.get("key") if isinstance(raw.get("key"), str) else "?"
    if missing:
        raise CloudConfigError(f"NEXTCLOUD_CLOUDS[{index}] ({key}) misses {', '.join(missing)}")
    if not _KEY.match(str(key)):
        raise CloudConfigError(f"NEXTCLOUD_CLOUDS[{index}] has a wrong key")
    url = _base_url(str(raw["url"]))
    if url is None:
        raise CloudConfigError(
            f"NEXTCLOUD_CLOUDS[{index}] ({key}) needs an https address without a path"
        )
    return Cloud(
        key=str(key),
        name=str(raw["name"]).strip(),
        url=url,
        client_id=str(raw["clientId"]),
        client_secret=str(raw["clientSecret"]),
    )


def parse_clouds(text: str) -> tuple[Cloud, ...]:
    """Read the list of clouds from the text of the setting; an empty text has none.

    Raises:
        CloudConfigError: The text is no JSON list, an entry is wrong, or two entries
            have the same key.
    """
    if not text.strip():
        return ()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CloudConfigError("NEXTCLOUD_CLOUDS is not JSON") from exc
    if not isinstance(raw, list):
        raise CloudConfigError("NEXTCLOUD_CLOUDS is not a JSON list")
    clouds = tuple(_entry(index, entry) for index, entry in enumerate(raw))
    keys = [cloud.key for cloud in clouds]
    if len(set(keys)) != len(keys):
        raise CloudConfigError("NEXTCLOUD_CLOUDS has a key twice")
    return clouds


@lru_cache(maxsize=4)
def _cached(text: str) -> tuple[Cloud, ...]:
    return parse_clouds(text)


def clouds(settings: Settings | None = None) -> tuple[Cloud, ...]:
    """The allowed clouds of the deploy settings, in the order of the list."""
    return _cached((settings or get_settings()).nextcloud_clouds)


def cloud_of(key: str, settings: Settings | None = None) -> Cloud | None:
    """The allowed cloud with this key, or None."""
    return next((cloud for cloud in clouds(settings) if cloud.key == key), None)
