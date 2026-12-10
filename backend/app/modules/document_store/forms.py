"""The definition of a document form and the ``data`` of its documents.

The rules: (spec 003340, 003341, 003342, 003343, 003344).

A document form holds sections of the form language (rules 000054 to 000057
of STUPA-MAKERS/templates) and signature fields (rule 000053). The models below accept only a
definition that the schema of the form language accepts (spec 003340). ``build_data`` turns
a definition and the values that a person typed into ``data`` of a dataset (spec 003344);
without typed values it is the empty print (spec 003365). The platform calculates nothing
and fills no value from its own data.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

type Line = Annotated[str, StringConstraints(min_length=1, max_length=200, pattern=r"^[^\n\r]*$")]
type Option = Annotated[str, StringConstraints(min_length=1, max_length=60)]

#: The value kinds of a row of a section ``fields`` (spec 003340).
VALUE_KINDS: tuple[str, ...] = (
    "text",
    "boxes",
    "date",
    "iban",
    "bic",
    "student-id",
    "amount",
    "choice",
    "markdown",
)
_BOX_KINDS = frozenset({"boxes", "date", "iban", "bic", "student-id"})
_MAX_EMPTY_ROWS = 40


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class ValueKind(_Model):
    """The value kind of a row of ``fields`` with its settings.

    The rules 000058 to 000070 of STUPA-MAKERS/templates hold the kinds.
    """

    kind: Literal[
        "text", "boxes", "date", "iban", "bic", "student-id", "amount", "choice", "markdown"
    ] = "text"
    groups: tuple[Annotated[int, Field(ge=1, le=34)], ...] | None = Field(
        default=None, min_length=1, max_length=12
    )
    between: Annotated[str, StringConstraints(min_length=1, max_length=1)] | None = None
    after: Annotated[str, StringConstraints(min_length=1, max_length=20)] | None = None
    options: tuple[Option, ...] | None = Field(default=None, min_length=1, max_length=8)

    @model_validator(mode="after")
    def _settings(self) -> ValueKind:
        if (self.kind == "boxes") != (self.groups is not None):
            raise ValueError("Only the kind boxes has groups, and it needs them.")
        if self.kind != "boxes" and (self.between is not None or self.after is not None):
            raise ValueError("Only the kind boxes has a mark between groups or a text after them.")
        if (self.kind == "choice") != (self.options is not None):
            raise ValueError("Only the kind choice has options, and it needs them.")
        if self.options is not None and len(set(self.options)) != len(self.options):
            raise ValueError("The options must differ.")
        return self


class FieldRow(_Model):
    """A row of a section ``fields``: a label and a value kind."""

    label: Line
    value: ValueKind = ValueKind()


class Column(_Model):
    """A column of a section ``table`` (rule 000055)."""

    label: Annotated[str, StringConstraints(max_length=200)]
    align: Literal["left", "right"] | None = None
    width: Annotated[float, Field(ge=5, le=150)] | None = None


class SumRow(_Model):
    """A row of a section ``sums`` (rule 000056)."""

    label: Line
    style: Literal["row", "result", "total"] | None = None


class Section(_Model):
    """One section of a document form (spec 003340)."""

    kind: Literal["fields", "table", "sums", "text"]
    title: Line | None = None
    rows: tuple[FieldRow, ...] | None = Field(default=None, max_length=200)
    columns: tuple[Column, ...] | None = Field(default=None, min_length=1, max_length=8)
    total: Line | None = None
    empty_rows: Annotated[int, Field(ge=0, le=_MAX_EMPTY_ROWS)] = Field(
        default=0, alias="emptyRows"
    )
    sums: tuple[SumRow, ...] | None = Field(default=None, max_length=200)
    body: Annotated[str, StringConstraints(max_length=200_000)] | None = None

    @model_validator(mode="after")
    def _parts(self) -> Section:
        wanted = {
            "fields": {"rows"},
            "table": {"columns", "total", "empty_rows"},
            "sums": {"sums"},
            "text": {"body"},
        }[self.kind]
        for name in ("rows", "columns", "total", "sums", "body"):
            if name not in wanted and getattr(self, name) is not None:
                raise ValueError(f"A section {self.kind} has no {name}.")
        if self.kind != "table" and self.empty_rows:
            raise ValueError("Only a table has empty rows.")
        if self.kind == "fields" and not self.rows:
            raise ValueError("A section fields needs a row.")
        if self.kind == "table" and not self.columns:
            raise ValueError("A table needs a column.")
        if self.kind == "text" and self.body is None:
            raise ValueError("A section text needs a body.")
        return self


class SignatureField(_Model):
    """A signature field of a document form (spec 003341)."""

    role: Line
    statement: Annotated[str, StringConstraints(min_length=1, max_length=300)] | None = None


class FormContent(_Model):
    """The sections and the signature fields of a document form (spec 003340, 003341)."""

    sections: tuple[Section, ...] = Field(default=(), max_length=200)
    signatures: tuple[SignatureField, ...] = Field(default=(), max_length=6)


def column_key(place: int) -> str:
    """The key of the column at ``place`` (from 0): the platform makes it (spec 003340)."""
    return f"c{place + 1}"


type Typed = dict[str, Any]


def _text(raw: object) -> str | None:
    return raw if isinstance(raw, str) and raw.strip() else None


def _value(kind: ValueKind, raw: object) -> object:
    """The value of the form language for a typed value of a row (spec 003344)."""
    match kind.kind:
        case "text":
            return _text(raw)
        case "markdown":
            text = _text(raw)
            return {"kind": "markdown", "value": text} if text is not None else None
        case "amount":
            cents = raw if isinstance(raw, int) and not isinstance(raw, bool) else None
            return {"kind": "amount", "value": cents}
        case "choice":
            chosen = [o for o in kind.options or () if isinstance(raw, list) and o in raw]
            return {"kind": "choice", "options": list(kind.options or ()), "value": chosen or None}
        case "boxes":
            return {
                "kind": "boxes",
                "groups": list(kind.groups or ()),
                **{k: v for k, v in (("between", kind.between), ("after", kind.after)) if v},
                "value": _text(raw),
            }
        case _:
            return {"kind": kind.kind, "value": _text(raw)}


def _at(items: object, place: int) -> object:
    return items[place] if isinstance(items, list) and place < len(items) else None


def _items(raw: object, key: str) -> list[object]:
    found = raw.get(key) if isinstance(raw, dict) else None
    return found if isinstance(found, list) else []


def _table(section: Section, typed: object) -> dict[str, Any]:
    columns = section.columns or ()
    rows = [
        {column_key(p): _text(_at(row, p)) for p in range(len(columns))}
        for row in _items(typed, "rows")
    ]
    empty = {column_key(p): None for p in range(len(columns))}
    total = typed.get("total") if isinstance(typed, dict) else None
    return {
        "columns": [
            {"key": column_key(place), "label": c.label}
            | ({"align": c.align} if c.align else {})
            | ({"width": c.width} if c.width is not None else {})
            for place, c in enumerate(columns)
        ],
        "rows": rows + [dict(empty) for _ in range(section.empty_rows)],
        **(
            {"total": {"label": section.total, "value": _text(total)}}
            if section.total is not None
            else {}
        ),
    }


def _body(section: Section, typed: object) -> dict[str, Any]:
    values = _items(typed, "values")
    match section.kind:
        case "fields":
            return {
                "fields": [
                    {"label": row.label, "value": _value(row.value, _at(values, place))}
                    for place, row in enumerate(section.rows or ())
                ]
            }
        case "table":
            return _table(section, typed)
        case "sums":
            return {
                "rows": [
                    {"label": row.label, "value": _text(_at(values, place))}
                    | ({"style": row.style} if row.style else {})
                    for place, row in enumerate(section.sums or ())
                ]
            }
        case "text":
            return {"body": section.body or ""}


def _section(section: Section, typed: object) -> dict[str, Any]:
    return {
        "kind": section.kind,
        **({"title": section.title} if section.title is not None else {}),
        **_body(section, typed),
    }


def build_data(
    content: FormContent, title: str, typed: Typed | None, day: date | None
) -> dict[str, Any]:
    """Build ``data`` of a document from a document form (spec 003344, 003365).

    ``typed`` holds one entry for each section, in the sequence of the form, and the names
    of the signature fields: ``{"sections": [{"values": [...]} | {"rows": [[...]],
    "total": ...}], "signatures": [...]}``. ``None`` is the empty print, which has no
    ``date``.
    """
    sections = typed.get("sections") if typed else None
    names = typed.get("signatures") if typed else None
    signatures = [
        {"name": _text(_at(names, place)), "role": s.role}
        | ({"statement": s.statement} if s.statement else {})
        for place, s in enumerate(content.signatures)
    ]
    return {
        "title": title,
        **({"date": day.isoformat()} if day is not None else {}),
        "sections": [
            _section(section, _at(sections, place))
            for place, section in enumerate(content.sections)
        ],
        **({"signatures": signatures} if signatures else {}),
    }


def labels(content: FormContent) -> dict[str, str]:
    """The label of each path of a form field (rule 000068; spec 003332).

    The path of a value of ``fields`` gets the label of its row, a cell of a table gets the
    label of its column, a total and a row of ``sums`` their label, and a signature field
    its role.
    """

    def of_section(base: str, section: Section) -> dict[str, str]:
        return {
            **{f"{base}/fields/{p}/value": row.label for p, row in enumerate(section.rows or ())},
            **{f"{base}/rows/{p}/value": row.label for p, row in enumerate(section.sums or ())},
            **{
                f"{base}/rows/*/{column_key(p)}": column.label
                for p, column in enumerate(section.columns or ())
            },
            **({f"{base}/total/value": section.total} if section.total is not None else {}),
        }

    return {
        **{
            path: label
            for place, section in enumerate(content.sections)
            for path, label in of_section(f"/sections/{place}", section).items()
        },
        **{f"/signatures/{p}": signature.role for p, signature in enumerate(content.signatures)},
    }


def label_of(path: str, known: dict[str, str]) -> str | None:
    """The label of a field path, with ``*`` for the number of a row of a table."""
    if path in known:
        return known[path]
    parts = path.split("/")
    if len(parts) == 6 and parts[3] == "rows":
        return known.get("/".join([*parts[:4], "*", parts[5]]))
    return None


def read_content(content: dict[str, Any]) -> FormContent:
    """Read the stored content of a form; a stored value always matches the model."""
    return FormContent.model_validate(content)


def data_labels(data: dict[str, Any]) -> dict[str, str]:
    """The label of each path of a form field, read from stored ``data`` (spec 003332)."""

    def labelled(items: object, key: str = "label") -> list[tuple[int, dict[str, Any]]]:
        return [
            (place, item)
            for place, item in enumerate(items if isinstance(items, list) else [])
            if isinstance(item, dict) and isinstance(item.get(key), str)
        ]

    def of_section(base: str, section: dict[str, Any]) -> dict[str, str]:
        total = section.get("total")
        sums = section.get("rows") if section.get("kind") == "sums" else None
        return {
            **{
                f"{base}/fields/{p}/value": row["label"]
                for p, row in labelled(section.get("fields"))
            },
            **{f"{base}/rows/{p}/value": row["label"] for p, row in labelled(sums)},
            **{
                f"{base}/rows/*/{column['key']}": str(column.get("label") or "")
                for _, column in labelled(section.get("columns"), "key")
            },
            **(
                {f"{base}/total/value": total["label"]}
                if isinstance(total, dict) and isinstance(total.get("label"), str)
                else {}
            ),
        }

    sections = data.get("sections")
    return {
        **{
            path: label
            for place, section in enumerate(sections if isinstance(sections, list) else [])
            if isinstance(section, dict)
            for path, label in of_section(f"/sections/{place}", section).items()
        },
        **{
            f"/signatures/{p}": signature["role"]
            for p, signature in labelled(data.get("signatures"), "role")
        },
    }
