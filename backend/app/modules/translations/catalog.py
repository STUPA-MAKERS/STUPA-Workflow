"""The UI text catalog: every key with its built-in DE and EN text (spec 003700).

The texts live only in `catalog/de.json` and `catalog/en.json` beside this module. They
are package data of the backend, so the api and the worker image hold them. The server
serves them to the frontend (`GET /api/i18n/catalog/{locale}`), refuses an override for
an unknown key and an override whose placeholders differ from the DE text, because a
lost `{count}` hides the number and an unknown placeholder shows literally. It also
serves the built-in texts to an admin who translates, and the document builders take
their fixed labels from them (spec 003363).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

_PLACEHOLDER = re.compile(r"\{(\w+)\}")

#: The directory that holds `de.json` and `en.json`, package data beside this module.
CATALOG_DIR = Path(__file__).resolve().parent / "catalog"

#: The locales of the built-in texts.
type BuiltinLocale = Literal["de", "en"]


@dataclass(frozen=True, slots=True)
class BuiltinText:
    """The built-in texts of one key. `en` is None where EN shows the DE text."""

    de: str
    en: str | None


@dataclass(frozen=True, slots=True)
class CatalogFile:
    """The bytes of the catalog of one locale and their strong ETag."""

    body: bytes
    etag: str


@cache
def catalog_file(locale: BuiltinLocale) -> CatalogFile:
    """Return the catalog of `locale` as it is on disk, with a strong ETag of its bytes."""
    body = (CATALOG_DIR / f"{locale}.json").read_bytes()
    return CatalogFile(body=body, etag=f'"{hashlib.sha256(body).hexdigest()}"')


def _read(locale: BuiltinLocale) -> dict[str, str]:
    data: dict[str, str] = json.loads(catalog_file(locale).body.decode("utf-8"))
    return data


@cache
def builtin_texts() -> dict[str, BuiltinText]:
    """Return every key with its built-in texts, sorted by key."""
    de = _read("de")
    en = _read("en")
    return {key: BuiltinText(de=de[key], en=en.get(key)) for key in sorted(de)}


@cache
def catalog() -> dict[str, tuple[str, ...]]:
    """Return every key with the sorted placeholder names of its DE text."""
    return {key: placeholders_of(text.de) for key, text in builtin_texts().items()}


def placeholders_of(text: str) -> tuple[str, ...]:
    """Return the placeholder names of `text`, sorted and without repeats."""
    return tuple(sorted(set(_PLACEHOLDER.findall(text))))
