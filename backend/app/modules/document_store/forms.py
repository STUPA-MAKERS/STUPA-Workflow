"""The definition of a document form and the ``data`` of its documents.

The rules: (spec 003340, 003341, 003342, 003343, 003344, 003422, 003423, 003424, 003425,
003427).

A document form holds sections of the form language (rules 000054 to 000057
of STUPA-MAKERS/templates) and signature fields (rule 000053). The models below accept only a
definition that the schema of the form language accepts (spec 003340). ``build_data`` turns
a definition and the values that a person typed into ``data`` of a dataset (spec 003344);
without typed values it is the empty print (spec 003365). The platform calculates nothing
and fills no value from its own data, except the number, the title and the address of a
chosen element (spec 003427). ``check_typed`` checks the typed values against the limits of
the form language, the formats and the required rows (spec 003422, 003423, 003424).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.forms.validation import pattern_matches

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
    "element",
)
#: The kinds of elements that a row ``element`` can name: the link kinds of the platform
#: without the outside systems and the web addresses (spec 003425).
type ElementKind = Literal[
    "application",
    "meeting",
    "agenda_item",
    "protocol",
    "vote",
    "appointment",
    "gremium",
    "invoice",
    "expense",
    "order",
    "event",
    "budget",
    "plan_version",
    "todo",
    "document",
]
#: The formats of a text value (spec 003423).
type FormatKind = Literal["email", "url", "number", "phone", "pattern"]
_BOX_KINDS = frozenset({"boxes", "date", "iban", "bic", "student-id"})
_MAX_EMPTY_ROWS = 40


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Format(_Model):
    """The format of a text value (spec 003423); ``pattern`` needs its error text."""

    kind: FormatKind
    pattern: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    error: Line | None = None

    @model_validator(mode="after")
    def _pattern(self) -> Format:
        if (self.kind == "pattern") != (self.pattern is not None):
            raise ValueError("Only the format pattern has a pattern, and it needs one.")
        if (self.kind == "pattern") != (self.error is not None):
            raise ValueError("Only the format pattern has an error text, and it needs one.")
        if self.pattern is not None:
            try:
                re.compile(self.pattern)
            except re.error as exc:
                raise ValueError("The pattern is not a valid regular expression.") from exc
        return self


class ValueKind(_Model):
    """The value kind of a row of ``fields`` with its settings.

    The rules 000058 to 000070 of STUPA-MAKERS/templates hold the kinds; ``element`` names
    an element of the platform (spec 003425).
    """

    kind: Literal[
        "text",
        "boxes",
        "date",
        "iban",
        "bic",
        "student-id",
        "amount",
        "choice",
        "markdown",
        "element",
    ] = "text"
    groups: tuple[Annotated[int, Field(ge=1, le=34)], ...] | None = Field(
        default=None, min_length=1, max_length=12
    )
    between: Annotated[str, StringConstraints(min_length=1, max_length=1)] | None = None
    after: Annotated[str, StringConstraints(min_length=1, max_length=20)] | None = None
    options: tuple[Option, ...] | None = Field(default=None, min_length=1, max_length=8)
    kinds: tuple[ElementKind, ...] | None = Field(default=None, min_length=1, max_length=15)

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
        if (self.kind == "element") != (self.kinds is not None):
            raise ValueError("Only the kind element has kinds, and it needs them.")
        if self.kinds is not None and len(set(self.kinds)) != len(self.kinds):
            raise ValueError("The kinds must differ.")
        return self


class FieldRow(_Model):
    """A row of a section ``fields``: a label, a value kind, the required mark and a format.

    Only a row of the value kind text has a format (spec 003423, 003424).
    """

    label: Line
    value: ValueKind = ValueKind()
    required: bool = False
    format: Format | None = None

    @model_validator(mode="after")
    def _format(self) -> FieldRow:
        if self.format is not None and self.value.kind != "text":
            raise ValueError("Only a text value has a format.")
        return self


class Column(_Model):
    """A column of a section ``table`` (rule 000055)."""

    label: Annotated[str, StringConstraints(max_length=200)]
    align: Literal["left", "right"] | None = None
    width: Annotated[float, Field(ge=5, le=150)] | None = None
    format: Format | None = None


class SumRow(_Model):
    """A row of a section ``sums`` (rule 000056)."""

    label: Line
    style: Literal["row", "result", "total"] | None = None
    format: Format | None = None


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
#: A dotted path of a value in ``data`` and its error, or None.
type Found = tuple[str, str | None]
#: The text and the address of each chosen element, by the place of its row:
#: ``(section, row) -> (text, link)`` (spec 003427).
type Elements = Mapping[tuple[int, int], tuple[str, str]]

#: The limits of the schema of the form language (spec 003422).
TEXT_MAX = 2000
MARKDOWN_MAX = 20000
NAME_MAX = 200
AMOUNT_MAX = 99_999_999
_IBAN = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")
_BIC = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")
_STUDENT_ID = re.compile(r"^[0-9]{6}$")
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_URL = re.compile(r"^https?://\S+$", re.IGNORECASE)
_NUMBER = re.compile(r"^[+-]?[0-9]+([.,][0-9]+)?$")
_PHONE = re.compile(r"^\+?[0-9 ()/-]+$")
_PHONE_DIGITS = 5


def _text(raw: object) -> str | None:
    return raw if isinstance(raw, str) and raw.strip() else None


def clean_code(raw: object) -> str | None:
    """An IBAN or a BIC without spaces and in capitals (spec 003422)."""
    text = _text(raw)
    return re.sub(r"\s+", "", text).upper() if text is not None else None


def _address(text: str, form: Format) -> str | None:
    """The link of a text by its format: ``mailto:``, ``tel:`` or the address (spec 003423)."""
    match form.kind:
        case "email":
            return f"mailto:{text.strip()}"
        case "phone":
            plus = "+" if text.strip().startswith("+") else ""
            return f"tel:{plus}{re.sub(r'[^0-9]', '', text)}"
        case "url":
            return text.strip()
        case _:
            return None


def _link_value(text: str, link: str) -> dict[str, str]:
    """A link object of a data field (rule 000074 of STUPA-MAKERS/templates)."""
    return {"kind": "link", "text": text, "link": link}


def _linked(text: str | None, form: Format | None) -> object:
    """A value of a data field: the text, or a link object for a format with a link."""
    link = _address(text, form) if text is not None and form is not None else None
    return _link_value(text, link) if text is not None and link is not None else text


def _linked_cell(text: str | None, form: Format | None) -> object:
    """A cell of a table: the text, or a text with a link (rule 000055)."""
    link = _address(text, form) if text is not None and form is not None else None
    return {"text": text, "link": link} if text is not None and link is not None else text


def _value(row: FieldRow, raw: object, element: tuple[str, str] | None) -> object:
    """The value of the form language for a typed value of a row (spec 003344)."""
    kind = row.value
    match kind.kind:
        case "text":
            return _linked(_text(raw), row.format)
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
        case "element":
            return _link_value(*element) if element is not None else None
        case "iban" | "bic":
            return {"kind": kind.kind, "value": clean_code(raw)}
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
        {column_key(p): _linked_cell(_text(_at(row, p)), c.format) for p, c in enumerate(columns)}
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


def _body(at: int, section: Section, typed: object, elements: Elements) -> dict[str, Any]:
    values = _items(typed, "values")
    match section.kind:
        case "fields":
            return {
                "fields": [
                    {
                        "label": row.label,
                        "value": _value(row, _at(values, p), elements.get((at, p))),
                    }
                    for p, row in enumerate(section.rows or ())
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


def _section(at: int, section: Section, typed: object, elements: Elements) -> dict[str, Any]:
    return {
        "kind": section.kind,
        **({"title": section.title} if section.title is not None else {}),
        **_body(at, section, typed, elements),
    }


def build_data(
    content: FormContent,
    title: str,
    typed: Typed | None,
    day: date | None,
    elements: Elements | None = None,
) -> dict[str, Any]:
    """Build ``data`` of a document from a document form (spec 003344, 003365).

    ``typed`` holds one entry for each section, in the sequence of the form, and the names
    of the signature fields: ``{"sections": [{"values": [...]} | {"rows": [[...]],
    "total": ...}], "signatures": [...]}``. ``None`` is the empty print, which has no
    ``date``. ``elements`` holds the text and the address of each chosen element.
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
            _section(place, section, _at(sections, place), elements or {})
            for place, section in enumerate(content.sections)
        ],
        **({"signatures": signatures} if signatures else {}),
    }


# ---- checks of the typed values (spec 003422, 003423, 003424) ----------------------------


def _iban_valid(code: str) -> bool:
    if not _IBAN.match(code):
        return False
    moved = code[4:] + code[:4]
    digits = "".join(str(int(ch, 36)) for ch in moved)
    return int(digits) % 97 == 1


def _phone(value: str) -> bool:
    return bool(_PHONE.match(value)) and len(re.sub(r"[^0-9]", "", value)) >= _PHONE_DIGITS


#: The check of each format with a fixed rule (spec 003423).
_FORMAT_CHECKS: Mapping[str, Callable[[str], bool]] = {
    "email": lambda value: bool(_EMAIL.match(value)),
    "url": lambda value: bool(_URL.match(value)),
    "number": lambda value: bool(_NUMBER.match(value)),
    "phone": _phone,
}


def _format_error(text: str, form: Format) -> str | None:
    """The error of a filled text against its format, else None (spec 003423)."""
    if form.kind == "pattern":
        return None if pattern_matches(form.pattern or "", text) else form.error
    return None if _FORMAT_CHECKS[form.kind](text.strip()) else f"The value is no {form.kind}."


def _text_error(raw: object, form: Format | None, limit: int = TEXT_MAX) -> str | None:
    text = _text(raw)
    if text is None:
        return None
    if len(text) > limit:
        return f"The value has more than {limit} characters."
    return _format_error(text, form) if form is not None else None


def _filled(kind: ValueKind, raw: object) -> bool:
    match kind.kind:
        case "amount":
            return isinstance(raw, int) and not isinstance(raw, bool)
        case "choice":
            return isinstance(raw, list) and bool(raw)
        case "element":
            return isinstance(raw, dict) and bool(raw.get("id"))
        case _:
            return _text(raw) is not None


def _kind_error(kind: ValueKind, raw: object) -> str | None:
    """The error of a filled value against the limits of its kind (spec 003422)."""
    match kind.kind:
        case "markdown":
            return _text_error(raw, None, MARKDOWN_MAX)
        case "boxes":
            text = _text(raw) or ""
            return (
                "The value is longer than its boxes."
                if len(text) > sum(kind.groups or ())
                else None
            )
        case "iban":
            return None if _iban_valid(clean_code(raw) or "") else "The IBAN is not valid."
        case "bic":
            return None if _BIC.match(clean_code(raw) or "") else "The BIC is not valid."
        case "student-id":
            return (
                None
                if _STUDENT_ID.match((_text(raw) or "").strip())
                else "The value is no student ID."
            )
        case "amount":
            return (
                "The amount is too large."
                if isinstance(raw, int) and abs(raw) > AMOUNT_MAX
                else None
            )
        case "element":
            ok = isinstance(raw, dict) and raw.get("kind") in (kind.kinds or ())
            return None if ok else "The element is not of a kind of the row."
        case "choice" | "date":
            return None
        case "text":
            return _text_error(raw, None)


def _row_error(row: FieldRow, raw: object, required: bool) -> str | None:
    if not _filled(row.value, raw):
        return "The value is required." if required and row.required else None
    if row.value.kind == "text":
        return _text_error(raw, row.format)
    return _kind_error(row.value, raw)


def _section_found(at: int, section: Section, typed: object, required: bool) -> list[Found]:
    base = f"sections.{at}"
    values = _items(typed, "values")
    match section.kind:
        case "fields":
            return [
                (f"{base}.fields.{p}.value", _row_error(row, _at(values, p), required))
                for p, row in enumerate(section.rows or ())
            ]
        case "table":
            total = typed.get("total") if isinstance(typed, dict) else None
            return [
                (f"{base}.rows.{r}.{column_key(p)}", _text_error(_at(row, p), c.format))
                for r, row in enumerate(_items(typed, "rows"))
                for p, c in enumerate(section.columns or ())
            ] + [(f"{base}.total.value", _text_error(total, None))]
        case "sums":
            return [
                (f"{base}.rows.{p}.value", _text_error(_at(values, p), row.format))
                for p, row in enumerate(section.sums or ())
            ]
        case "text":
            return []


def _section_errors(
    at: int, section: Section, typed: object, required: bool
) -> list[dict[str, str]]:
    return [
        {"field": field, "msg": msg}
        for field, msg in _section_found(at, section, typed, required)
        if msg is not None
    ]


def check_typed(
    content: FormContent, typed: Typed | None, *, required: bool
) -> list[dict[str, str]]:
    """The errors of the typed values, each with the dotted path of its value in ``data``.

    ``required`` is off for the print for filling by hand (spec 003424).
    """
    sections = typed.get("sections") if typed else None
    names = typed.get("signatures") if typed else None
    return [
        *(
            error
            for place, section in enumerate(content.sections)
            for error in _section_errors(place, section, _at(sections, place), required)
        ),
        *(
            {"field": f"signatures.{p}.name", "msg": msg}
            for p in range(len(content.signatures))
            if (msg := _text_error(_at(names, p), None, NAME_MAX)) is not None
        ),
    ]


def chosen_elements(
    content: FormContent, typed: Typed | None
) -> dict[tuple[int, int], tuple[str, str]]:
    """The kind and the id of each chosen element, by the place of its row (spec 003427).

    A value of another kind than the kinds of its row is no choice.
    """
    sections = typed.get("sections") if typed else None
    return {
        (at, p): (str(raw["kind"]), str(raw["id"]))
        for at, section in enumerate(content.sections)
        if section.kind == "fields"
        for p, row in enumerate(section.rows or ())
        if row.value.kind == "element"
        and isinstance(raw := _at(_items(_at(sections, at), "values"), p), dict)
        and raw.get("kind") in (row.value.kinds or ())
        and isinstance(raw.get("id"), str)
    }


def element_path(at: int, row: int) -> str:
    """The dotted path of the value of a row in ``data``."""
    return f"sections.{at}.fields.{row}.value"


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
