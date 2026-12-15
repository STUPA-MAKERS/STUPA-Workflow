"""The document of a version of a Haushaltsplan (spec 003354, 003355).

The export of a version is the document with ``from`` = the plan version, of the format
``form`` (rule 000052 of STUPA-MAKERS/templates): the head as a section of fields, each
side as a table, and the balance as a section of sums. The figures come from the ``plan``
config of a :class:`~app.modules.budget.plan_export.PlanFile`, the same texts as the
sheet, so an old snapshot of a vote shows as it was. ``data`` holds no day of the export,
so a second export of the same figures adds no version (spec 003333).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final
from uuid import UUID

from sqlalchemy import select

from app.modules.budget import plan_export
from app.modules.budget.plan_export import PlanExport, PlanFile
from app.modules.budget.plan_schemas import PlanOut
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_models import Budget
from app.modules.document_store.models import DocumentType
from app.modules.document_store.service import Content, DocumentStore, Element, Revision
from app.modules.teams.members import meeting_team
from app.modules.translations.service import TranslationService

#: The prefix of the texts of a plan in the text catalog (spec 003363).
TEXTS: Final = "documents.plan."
#: The header of a document has one line of at most 40 characters.
_TITLE_LENGTH: Final = 40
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


def _note(cells: Sequence[str], headers: Sequence[str], blocked: str) -> str:
    """The Vermerke, the blocked amount and the Erläuterung of a line, as one text."""
    texts = ((h, cells[i] if i < len(cells) else "") for i, h in enumerate(headers))
    return " · ".join(
        f"{blocked} {text}" if header == "Gesperrt" else text
        for header, text in texts
        if header in _NOTES and text
    )


def _row(
    row: Mapping[str, Any], keys: Sequence[tuple[int, str]], headers: Sequence[str], blocked: str
) -> dict[str, Any]:
    cells = _cells(row)
    raw = row.get("depth")
    depth = raw if isinstance(raw, int) and raw > 0 else 0
    style = "total" if row.get("kind") == "sum" else ("group" if depth == 0 else None)
    out = {k: cells[i] if i < len(cells) else "" for i, k in keys}
    note = _note(cells, headers, blocked)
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
    rows: Sequence[Mapping[str, Any]],
    keys: Sequence[tuple[int, str]],
    headers: Sequence[str],
    blocked: str,
) -> list[dict[str, Any]]:
    """A table per group row of the sheet, with the lines and the sum that follow it."""
    starts = [i for i, r in enumerate(rows) if r.get("kind") == "group"]
    ends = [*starts[1:], len(rows)][: len(starts)]
    return [
        {
            "kind": "table",
            "title": _name_cell(rows[start]),
            "rows": [
                _row(r, keys, headers, blocked)
                for r in rows[start + 1 : end]
                if r.get("kind") in ("line", "sum")
            ],
        }
        for start, end in zip(starts, ends, strict=True)
    ]


def _balance(row: Mapping[str, Any], year: str, fallback: str) -> dict[str, Any]:
    cells = _cells(row)
    return {
        "label": f"{_name_cell(row)} {year}".strip() or fallback,
        "value": cells[2] if len(cells) > 2 else "",
        "style": "total",
    }


def plan_data(file: PlanFile, texts: Mapping[str, str], title: str | None) -> dict[str, Any]:
    """``data`` of the document of a plan version (spec 003355).

    ``title`` is the title of the assignment (spec 003354); without one the title of the
    plan, cut at 40 characters.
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
    headers = [str(h) for h in plan.get("headers") or []]
    money = {m for m in plan.get("money") or [] if isinstance(m, int)}
    keys = [(i, k) for i, h in enumerate(headers) if (k := _key_of(i, h))][:MAX_COLUMNS]
    rows = _rows(plan)
    blocked = texts.get(TEXTS + "blocked", "")
    tables = _sides(rows, keys, headers, blocked)
    balance = texts.get(TEXTS + "balance", "-")
    sums = [_balance(r, year, balance) for r in rows if r.get("kind") == "balance"]
    columns = _columns(keys, headers, money)
    mark = str(plan.get("mark") or "")[:_WATERMARK]
    fields = [{"label": label, "value": value} for label, value in pairs]
    own = plan_title(file) or "-"
    return {
        "title": title or (own if len(own) <= _TITLE_LENGTH else own[: _TITLE_LENGTH - 1] + "…"),
        **({"watermark": mark} if mark else {}),
        "sections": [
            *(
                [{"kind": "fields", "title": texts.get(TEXTS + "head", "-"), "fields": fields}]
                if fields
                else []
            ),
            *({**t, "columns": columns} for t in tables),
            *([{"kind": "sums", "rows": sums}] if sums else []),
        ],
    }


async def plan_pdf(
    store: DocumentStore,
    file: PlanFile,
    version_id: UUID | None,
    actor: UUID | None,
    *,
    correspondent: str | None = None,
    path: str = "/budget/plan",
    stored: bool = True,
    compare: bool = True,
) -> bytes:
    """The PDF of a plan version: the current version of its document (spec 003335).

    ``correspondent`` is the name of the Gremium of the budget (spec 003325) and ``path``
    the address of the plan on the platform. A file without a version (the kept file of a
    vote on a deleted draft) and an Anlage of a protocol (``stored`` false) are no
    document; their PDF is not stored (spec 003337).

    Raises:
        ValidationProblem: The errors of the service (422).
        ServiceUnavailableError: ``documents_not_configured`` or
            ``documents_service_unavailable``.
    """
    type_id = await store.session.scalar(select(DocumentType.id).where(DocumentType.kind == "plan"))
    if type_id is None:  # pragma: no cover - the migration makes the type
        raise ValueError("The Haushaltsplan has no document type.")
    base = store.settings.public_base_url.rstrip("/")

    async def build(revision: Revision) -> Content:
        texts = await TranslationService(store.session).default_texts(TEXTS)
        return Content("form", plan_data(file, texts, revision.title))

    element = Element(
        kind="plan_version",
        id=version_id or type_id,
        type_id=type_id,
        title=plan_title(file),
        correspondent=correspondent,
        uri=f"{base}{path}",
    )
    if version_id is None or not stored:
        return await store.view(element, build)
    return (await store.render_element(element, build, actor, compare=compare)).pdf


async def plan_version_pdf(
    store: DocumentStore,
    version_id: UUID,
    actor: UUID | None,
    *,
    today: date,
    compare: bool = True,
) -> tuple[bytes, PlanExport, PlanOut]:
    """The document of a plan version with its Gremium and its address (spec 003335).

    Returns:
        The PDF, the export of the version and the plan.

    Raises:
        NotFoundError: The version does not exist.
    """
    service = BudgetTreeService(store.session, storage=store.storage, settings=store.settings)
    plan = await service.plan_of_version(version_id)
    export = await service.plan_export(version_id, today)
    budget = await store.session.get(Budget, plan.budget_id)
    gremium_id = budget.gremium_id if budget is not None else None
    gremium = await meeting_team(store.session, gremium_id) if gremium_id else None
    pdf = await plan_pdf(
        store,
        plan_export.plan_file(export),
        version_id,
        actor,
        correspondent=gremium.name if gremium is not None else None,
        path=f"/budget/plan?budget={plan.budget_id}&fy={plan.fiscal_year_id}",
        compare=compare,
    )
    return pdf, export, plan


def plan_title(file: PlanFile) -> str | None:
    """The title of the plan of a file, as a list shows it (spec 003324)."""
    plan = file.config.get("plan")
    title = plan.get("title") if isinstance(plan, Mapping) else None
    return title if isinstance(title, str) else None
