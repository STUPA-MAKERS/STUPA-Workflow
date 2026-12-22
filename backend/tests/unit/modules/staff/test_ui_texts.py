"""The texts of the feature Personal are UI texts in German and English (spec 003633)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[5]
_CATALOG = _ROOT / "backend" / "app" / "modules" / "translations" / "catalog"
_FRONTEND = _ROOT / "frontend" / "src" / "app"
_PREFIXES = (
    "staff.",
    "admin.staff.",
    "admin.nav.staff",
    "admin.nav.group.staff",
    "nav.staff",
    "nav.rail.staff",
)
_USED = re.compile(r"'((?:admin\.)?staff\.[A-Za-z0-9_.]+)'")


def _texts(locale: str) -> dict[str, str]:
    return json.loads((_CATALOG / f"{locale}.json").read_text(encoding="utf-8"))


def _of_feature(texts: dict[str, str]) -> dict[str, str]:
    return {key: text for key, text in texts.items() if key.startswith(_PREFIXES)}


def _used_keys() -> set[str]:
    """Return the whole text keys of the feature that the frontend names."""
    files = [
        path
        for folder in ("pages/staff", "pages/admin/staff", "core/staff")
        for path in (_FRONTEND / folder).rglob("*")
        if path.suffix in {".ts", ".html"} and not path.name.endswith(".spec.ts")
    ]
    found = {key for path in files for key in _USED.findall(path.read_text(encoding="utf-8"))}
    return {key for key in found if not key.endswith(".")}


def test_each_text_of_the_feature_is_in_both_catalogues() -> None:
    german, english = _of_feature(_texts("de")), _of_feature(_texts("en"))
    assert german
    assert sorted(german) == sorted(english)
    assert [key for key, text in {**german, **english}.items() if not text.strip()] == []


def test_each_text_key_of_the_frontend_is_in_the_catalogue() -> None:
    german = _texts("de")
    assert sorted(key for key in _used_keys() if key not in german) == []


@pytest.mark.parametrize(
    ("key", "german", "english"),
    [
        ("staff.name", "Personal", "Staff"),
        ("staff.kind.vacation", "Urlaub", "Vacation"),
        ("staff.kind.timeOff", "Zeitausgleich", "Time off"),
        ("staff.kind.sickness", "Krankheit", "Sickness"),
    ],
)
def test_the_fixed_names_of_the_feature(key: str, german: str, english: str) -> None:
    assert _texts("de")[key] == german
    assert _texts("en")[key] == english
