"""(spec 003702): no name in the code, the API or the database says Gremium or committee."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.db import Base
from app.main import create_app

_ROOT = Path(__file__).resolve().parents[3]
_WORD = re.compile("gremi|committee", re.IGNORECASE)
#: The one place that must know an old name: the label read of an audit entry from the
#: time before the migration, which keeps its stored target type (spec 003703).
_ALLOWED = {("backend/app/modules/audit_log/service.py", 'OLD_TEAM_TARGET = "gremium"')}
_TREES = ("backend/app", "backend/worker", "mcp/antragsplattform_mcp")
_SUFFIXES = {".py", ".json", ".yaml", ".yml", ".j2", ".html", ".md", ".txt"}


def _hits() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for tree in _TREES:
        for path in sorted((_ROOT / tree).rglob("*")):
            if not path.is_file() or path.suffix not in _SUFFIXES or "__pycache__" in path.parts:
                continue
            rel = path.relative_to(_ROOT).as_posix()
            if _WORD.search(rel):
                found.append((rel, "<path>"))
            for line in path.read_text(encoding="utf-8").splitlines():
                if _WORD.search(line) and (rel, line.strip()) not in _ALLOWED:
                    found.append((rel, line.strip()))
    return found


def test_the_code_holds_none_of_the_words() -> None:
    assert _hits() == []


def test_no_column_holds_the_words() -> None:
    names = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
    ]
    assert [n for n in [*Base.metadata.tables, *names] if _WORD.search(n)] == []


def _names(value: Any) -> list[str]:
    if isinstance(value, dict):
        out = [str(k) for k in value]
        for item in value.values():
            out += _names(item)
        return out
    if isinstance(value, list):
        return [n for item in value for n in _names(item)]
    return []


def test_the_openapi_document_holds_none_of_the_words() -> None:
    document = create_app().openapi()
    params = [
        p["name"]
        for ops in document["paths"].values()
        for op in ops.values()
        if isinstance(op, dict)
        for p in op.get("parameters", [])
    ]
    names = [*document["paths"], *params, *_names(document.get("components", {}))]
    assert [n for n in names if _WORD.search(n)] == []
