"""The recommended content of a document type and the ``data`` built from it.

The rules: (spec 003310, 003312, 003313).

A document type of STUPA-MAKERS/templates takes a form as its ``data`` (rule 000052 there):
sections of the kinds ``fields``, ``table``, ``sums`` and ``text``, and signature fields.
Its ``recommended.json`` (rule 000062 there) fixes the usual content: the sections, their
titles, the labels, the columns and the roles. :func:`form_of` reads that schema into a
:class:`RecommendedForm`; :func:`build` writes the ``data`` of a document from it and from
the values of its slots.

A slot is one value that a mapping or a person fills. Its key is stable for one edition:

* ``date``: the date of the document (``data.date``).
* ``s<i>.f<j>``: the value of field ``j`` of section ``i`` (kind ``fields``).
* ``s<i>.rows``: the rows of section ``i`` (kind ``table``), a list of objects by column key;
  for a mapping the source of the list, with ``s<i>.c.<key>`` as the source of a column.
* ``s<i>.total``: the value of the total row of a table.
* ``s<i>.r<j>``: the value of row ``j`` of section ``i`` (kind ``sums``).
* ``s<i>.body``: the body of section ``i`` (kind ``text``).
* ``g<k>.name``: the name of signature field ``k``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

#: The kinds of a value with boxes that need no more than the kind (rule 000060 there).
PRESET_KINDS = ("date", "iban", "bic", "student-id", "amount")

ValueKind = Literal["text", "date", "iban", "bic", "student-id", "amount"]


@dataclass(frozen=True, slots=True)
class FieldSlot:
    """One row of a section ``fields``: its label and the kind of its value."""

    label: str
    kind: ValueKind


@dataclass(frozen=True, slots=True)
class Column:
    """One column of a section ``table``."""

    key: str
    label: str
    align: str | None = None
    width: float | None = None


@dataclass(frozen=True, slots=True)
class SumRow:
    """One row of a section ``sums``."""

    label: str
    style: str | None = None


@dataclass(frozen=True, slots=True)
class Section:
    """One section of the recommended content."""

    kind: Literal["fields", "table", "sums", "text"]
    title: str | None
    fields: tuple[FieldSlot, ...] = ()
    columns: tuple[Column, ...] = ()
    total: str | None = None
    rows: tuple[SumRow, ...] = ()


@dataclass(frozen=True, slots=True)
class SignatureSlot:
    """One signature field: its role and the text that the person confirms."""

    role: str
    statement: str | None = None


@dataclass(frozen=True, slots=True)
class RecommendedForm:
    """The recommended content of an edition (rule 000062 of STUPA-MAKERS/templates)."""

    sections: tuple[Section, ...]
    signatures: tuple[SignatureSlot, ...]

    def slots(self) -> tuple[str, ...]:
        """The keys of each slot that a mapping can fill, in the order of the document."""
        keys: list[str] = ["date"]
        for i, section in enumerate(self.sections):
            keys += _section_slots(i, section)
        keys += [f"g{k}.name" for k in range(len(self.signatures))]
        return tuple(keys)


def _section_slots(i: int, section: Section) -> list[str]:
    match section.kind:
        case "fields":
            return [f"s{i}.f{j}" for j in range(len(section.fields))]
        case "table":
            if not section.columns:
                return []
            cells = [f"s{i}.c.{c.key}" for c in section.columns]
            return [f"s{i}.rows", *cells, *([f"s{i}.total"] if section.total else [])]
        case "sums":
            return [f"s{i}.r{j}" for j in range(len(section.rows))]
        case "text":
            return [f"s{i}.body"]


def _const(node: object, key: str) -> object:
    if not isinstance(node, Mapping):
        return None
    props = node.get("properties")
    if not isinstance(props, Mapping):
        return None
    entry = props.get(key)
    return entry.get("const") if isinstance(entry, Mapping) else None


def _items(node: object, key: str) -> list[Any]:
    if not isinstance(node, Mapping):
        return []
    props = node.get("properties")
    entry = props.get(key) if isinstance(props, Mapping) else None
    found = entry.get("prefixItems") if isinstance(entry, Mapping) else None
    return list(found) if isinstance(found, list) else []


def _sub(node: object, key: str) -> object:
    if not isinstance(node, Mapping):
        return None
    props = node.get("properties")
    return props.get(key) if isinstance(props, Mapping) else None


def _value_kind(node: object) -> ValueKind:
    kind = _const(node, "kind")
    return kind if kind in PRESET_KINDS else "text"


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _columns(node: object) -> tuple[Column, ...]:
    found = _const(node, "columns")
    if not isinstance(found, list):
        return ()
    return tuple(
        Column(
            key=str(c["key"]),
            label=str(c.get("label", c["key"])),
            align=_text(c.get("align")),
            width=float(c["width"]) if isinstance(c.get("width"), int | float) else None,
        )
        for c in found
        if isinstance(c, Mapping) and isinstance(c.get("key"), str)
    )


def _section(node: object) -> Section | None:
    kind = _const(node, "kind")
    title = _text(_const(node, "title"))
    match kind:
        case "fields":
            fields = tuple(
                FieldSlot(label=str(_const(f, "label") or ""), kind=_value_kind(_sub(f, "value")))
                for f in _items(node, "fields")
            )
            return Section("fields", title, fields=fields)
        case "table":
            total = _text(_const(_sub(node, "total"), "label"))
            return Section("table", title, columns=_columns(node), total=total)
        case "sums":
            rows = tuple(
                SumRow(label=str(_const(r, "label") or ""), style=_text(_const(r, "style")))
                for r in _items(node, "rows")
            )
            return Section("sums", title, rows=rows)
        case "text":
            return Section("text", title)
        case _:
            return None


def form_of(recommended: Mapping[str, Any] | None) -> RecommendedForm | None:
    """Read the recommended content of an edition; None without one or with no sections."""
    if not recommended:
        return None
    sections = tuple(s for s in map(_section, _items(recommended, "sections")) if s is not None)
    if not sections:
        return None
    signatures = tuple(
        SignatureSlot(role=str(_const(g, "role") or ""), statement=_text(_const(g, "statement")))
        for g in _items(recommended, "signatures")
    )
    return RecommendedForm(sections, signatures)


# --- the data -----------------------------------------------------------------------------


def _plain(value: object) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, Decimal | int | float):
        return format(value, "f") if isinstance(value, Decimal) else str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value if isinstance(value, str) else None


def _day(value: object) -> str | None:
    text = _plain(value)
    if text is None:
        return None
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return None


def _cents(value: object) -> int | None:
    text = _plain(value)
    if text is None:
        return None
    try:
        amount = Decimal(text.replace(" ", "").replace(",", "."))
    except InvalidOperation:
        return None
    return int((amount * 100).to_integral_value())


def _compact(value: object) -> str | None:
    text = _plain(value)
    return None if text is None else "".join(text.split()).upper()


def field_value(kind: ValueKind, value: object) -> object:
    """The value of a data field of this kind (rule 000058, 000060 of STUPA-MAKERS/templates)."""
    match kind:
        case "text":
            return _plain(value)
        case "date":
            return {"kind": "date", "value": _day(value)}
        case "amount":
            return {"kind": "amount", "value": _cents(value)}
        case "iban" | "bic":
            return {"kind": kind, "value": _compact(value)}
        case "student-id":
            return {"kind": kind, "value": _plain(value)}


def _row(columns: tuple[Column, ...], entry: object) -> dict[str, Any]:
    cells = entry if isinstance(entry, Mapping) else {}
    return {c.key: _plain(cells.get(c.key)) for c in columns}


def _column_out(column: Column) -> dict[str, Any]:
    out: dict[str, Any] = {"key": column.key, "label": column.label}
    if column.align:
        out["align"] = column.align
    if column.width is not None:
        out["width"] = column.width
    return out


def _section_data(i: int, section: Section, values: Mapping[str, object]) -> dict[str, Any]:
    head: dict[str, Any] = {"kind": section.kind}
    if section.title:
        head["title"] = section.title
    match section.kind:
        case "fields":
            fields = [
                {"label": f.label, "value": field_value(f.kind, values.get(f"s{i}.f{j}"))}
                for j, f in enumerate(section.fields)
            ]
            return {**head, "fields": fields}
        case "table":
            listed = values.get(f"s{i}.rows")
            rows = [_row(section.columns, e) for e in listed] if isinstance(listed, list) else []
            total = (
                {"total": {"label": section.total, "value": _plain(values.get(f"s{i}.total"))}}
                if section.total
                else {}
            )
            return {
                **head,
                "columns": [_column_out(c) for c in section.columns],
                "rows": rows,
                **total,
            }
        case "sums":
            rows = [
                {
                    "label": r.label,
                    "value": _plain(values.get(f"s{i}.r{j}")),
                    **({"style": r.style} if r.style else {}),
                }
                for j, r in enumerate(section.rows)
            ]
            return {**head, "rows": rows}
        case "text":
            return {**head, "body": _plain(values.get(f"s{i}.body")) or ""}


def build(form: RecommendedForm, values: Mapping[str, object]) -> dict[str, Any]:
    """The ``data`` of a document of the type from the values of its slots (spec 003310).

    A slot without a value keeps the recommended content: an empty value is ``null``, which
    the document shows as an area for handwriting.
    """
    day = _day(values.get("date"))
    sections = [
        _section_data(i, s, values)
        for i, s in enumerate(form.sections)
        if s.kind != "table" or s.columns
    ]
    signatures = [
        {
            "name": _plain(values.get(f"g{k}.name")),
            "role": g.role,
            **({"statement": g.statement} if g.statement else {}),
        }
        for k, g in enumerate(form.signatures)
    ]
    return {
        **({"date": day} if day else {}),
        "sections": sections,
        **({"signatures": signatures} if signatures else {}),
    }


def form_json(form: RecommendedForm | None) -> dict[str, Any] | None:
    """The recommended content as the JSON of the catalog of the platform, with the slots."""
    if form is None:
        return None
    return {
        "sections": [
            {
                "kind": s.kind,
                "title": s.title,
                "fields": [{"label": f.label, "kind": f.kind} for f in s.fields],
                "columns": [_column_out(c) for c in s.columns],
                "total": s.total,
                "rows": [{"label": r.label, "style": r.style} for r in s.rows],
            }
            for s in form.sections
        ],
        "signatures": [{"role": g.role, "statement": g.statement} for g in form.signatures],
        "slots": list(form.slots()),
    }
