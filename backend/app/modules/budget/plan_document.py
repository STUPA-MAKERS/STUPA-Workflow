"""The PDF of a version of a Haushaltsplan through the document service (spec 003315).

The export of a version and its Anlage in a protocol are documents of the type
``VS-FIN-HHP-01`` of STUPA-MAKERS/templates, with ``from`` = the plan version. Their
``data`` is a form (rule 000052 there): the head as a section of fields, each side
(Einnahmen, Ausgaben) as a table, and the balance as a section of sums. The figures come
from the ``plan`` config of a :class:`~app.modules.budget.plan_export.PlanFile`, the same
texts as the sheet, so an old snapshot of a vote prints as it was.

A render with the same ``data`` as the current version of the document gives its stored
PDF; a render with other ``data`` adds a version (spec 003309).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final
from uuid import UUID

from sqlalchemy import select

from app.modules.budget.plan_export import PlanFile
from app.modules.document_store.models import Document
from app.modules.document_store.service import DocumentStore, NewDocument
from app.shared.errors import ValidationProblem

#: The document type of a Haushaltsplan in the catalog.
PLAN_TYPE: Final = "VS-FIN-HHP-01"
#: The most columns of a table of the form language (rule 000055 of STUPA-MAKERS/templates).
MAX_COLUMNS: Final = 8
#: The width in millimeters of the column of the key and of a column of an amount.
NARROW: Final = 24
_WATERMARK: Final = 40
#: The keys of the columns of the recommended content, by their place in the sheet.
_KEY: Final = "key"
_NAME: Final = "name"
_NOTES: Final = frozenset({"Vermerke", "Gesperrt", "Erläuterung"})


def _rows(plan: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    rows = plan.get("rows")
    return [r for r in rows if isinstance(r, Mapping)] if isinstance(rows, list) else []


def _cells(row: Mapping[str, Any]) -> list[str]:
    cells = row.get("cells")
    return [str(c or "") for c in cells] if isinstance(cells, list) else []


def _key_of(index: int, header: str) -> str | None:
    """The key of a column of the sheet in the form, or None for a part of the note."""
    if header in _NOTES:
        return None
    if index == 0:
        return _KEY
    if index == 1:
        return _NAME
    if index == 2:
        return "amount"
    if header == "Ansatz bisher":
        return "base"
    if header == "Änderung":
        return "change"
    return "actual" if header.startswith("Ist") else "previous"


def _columns(
    keys: Sequence[tuple[int, str]], headers: Sequence[str], money: set[int]
) -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": headers[i],
            **({"align": "right"} if i in money else {}),
            **({"width": NARROW} if i in money or key == _KEY else {}),
        }
        for i, key in keys
    ]


def _note(cells: Sequence[str], headers: Sequence[str]) -> str:
    """The Vermerke, the blocked amount and the Erläuterung of a line, as one text."""
    texts = ((h, cells[i] if i < len(cells) else "") for i, h in enumerate(headers))
    return " · ".join(
        f"gesperrt {text}" if header == "Gesperrt" else text
        for header, text in texts
        if header in _NOTES and text
    )


def _row(
    row: Mapping[str, Any], keys: Sequence[tuple[int, str]], headers: Sequence[str]
) -> dict[str, Any]:
    cells = _cells(row)
    raw = row.get("depth")
    depth = raw if isinstance(raw, int) and raw > 0 else 0
    style = "total" if row.get("kind") == "sum" else ("group" if depth == 0 else None)
    out = {k: cells[i] if i < len(cells) else "" for i, k in keys}
    note = _note(cells, headers)
    return {
        **({"style": style} if style else {}),
        **({"indent": min(depth, 6)} if depth else {}),
        **out,
        **({_NAME: {"text": out.get(_NAME) or "", "note": note}} if note else {}),
    }


def _name_cell(row: Mapping[str, Any]) -> str:
    cells = _cells(row)
    return cells[1] if len(cells) > 1 else ""


def _sides(
    rows: Sequence[Mapping[str, Any]], keys: Sequence[tuple[int, str]], headers: Sequence[str]
) -> list[dict[str, Any]]:
    """A table per group row of the sheet, with the lines and the sum that follow it."""
    starts = [i for i, r in enumerate(rows) if r.get("kind") == "group"]
    ends = [*starts[1:], len(rows)][: len(starts)]
    return [
        {
            "kind": "table",
            "title": _name_cell(rows[start]),
            "rows": [
                _row(r, keys, headers)
                for r in rows[start + 1 : end]
                if r.get("kind") in ("line", "sum")
            ],
        }
        for start, end in zip(starts, ends, strict=True)
    ]


def _balance(row: Mapping[str, Any], year: str) -> dict[str, Any]:
    cells = _cells(row)
    return {
        "label": f"{_name_cell(row)} {year}".strip() or "Saldo",
        "value": cells[2] if len(cells) > 2 else "",
        "style": "total",
    }


def plan_data(file: PlanFile, today: date) -> dict[str, Any]:
    """The ``data`` of the document of a plan version, from its PDF request.

    It follows the recommended content of the type (rule 000051 of STUPA-MAKERS/templates):
    the section Angaben, a table per side with the keys of the columns, and the balance.
    """
    found = file.config.get("plan")
    plan: Mapping[str, Any] = found if isinstance(found, Mapping) else {}
    head = plan.get("head")
    pairs = [
        (str(pair[0]), str(pair[1]))
        for pair in (head if isinstance(head, list) else [])
        if isinstance(pair, list) and len(pair) == 2
    ]
    year = dict(pairs).get("Haushaltsjahr", "")
    fields = [
        *({"label": label, "value": value} for label, value in pairs),
        {"label": "Datum", "value": today.strftime("%d.%m.%Y")},
    ]
    headers = [str(h) for h in plan.get("headers") or []]
    money = {m for m in plan.get("money") or [] if isinstance(m, int)}
    keys = [(i, k) for i, h in enumerate(headers) if (k := _key_of(i, h))][:MAX_COLUMNS]
    rows = _rows(plan)
    tables = _sides(rows, keys, headers)
    sums = [_balance(r, year) for r in rows if r.get("kind") == "balance"]
    columns = _columns(keys, headers, money)
    mark = str(plan.get("mark") or "")[:_WATERMARK]
    return {
        "date": today.isoformat(),
        **({"watermark": mark} if mark else {}),
        "sections": [
            {"kind": "fields", "title": "Angaben", "fields": fields},
            *({**t, "columns": columns} for t in tables),
            *([{"kind": "sums", "rows": sums}] if sums else []),
        ],
    }


def _stable(data: Mapping[str, Any]) -> Mapping[str, Any]:
    """The data without the day of the export, to compare two renders of one version."""
    sections = data.get("sections")
    head = sections[0] if isinstance(sections, list) and sections else {}
    fields = head.get("fields") if isinstance(head, Mapping) else None
    kept = [f for f in fields or [] if isinstance(f, Mapping) and f.get("label") != "Datum"]
    rest = sections[1:] if isinstance(sections, list) else []
    return {
        "watermark": data.get("watermark"),
        "sections": [{**head, "fields": kept}, *rest] if head else rest,
    }


async def plan_pdf(
    store: DocumentStore, file: PlanFile, version_id: UUID | None, today: date
) -> bytes:
    """The PDF of a plan version as a document with ``from`` = the version (spec 003315).

    A file without a version (the kept file of a vote on a deleted draft) gives a
    document without ``from``.

    Raises:
        ValidationProblem: ``document_type_unknown`` when the catalog has no plan type,
            or the errors of the service.
        ServiceUnavailableError: ``documents_service_unavailable``.
    """
    found_type = (await store.catalog()).find(PLAN_TYPE)
    if found_type is None:
        raise ValidationProblem(
            "The catalog has no document type for a Haushaltsplan.",
            code="document_type_unknown",
            errors=[{"field": "type", "msg": "document_type_unknown"}],
        )
    data = plan_data(file, today)
    found = (
        await store.session.scalar(
            select(Document).where(
                Document.from_kind == "plan_version", Document.from_id == version_id
            )
        )
        if version_id is not None
        else None
    )
    if found is None:
        made = await store.make_pdf(
            NewDocument(
                doc_type=PLAN_TYPE,
                edition=found_type.newest,
                data=data,
                title=_title(file),
                source=("plan_version", version_id) if version_id is not None else None,
            ),
            None,
        )
        return made[1]
    current = await store.version(found)
    stored = current.dataset.get("data") if current.dataset else None
    if isinstance(stored, Mapping) and _stable(stored) == _stable(data):
        return await store.pdf(current)
    return (await store.render_again(found, data, None))[1]


def _title(file: PlanFile) -> str | None:
    plan = file.config.get("plan")
    title = plan.get("title") if isinstance(plan, Mapping) else None
    return title if isinstance(title, str) else None
