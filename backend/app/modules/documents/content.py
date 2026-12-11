"""The content of the document of an Antrag (spec 003346, 003347, 003363).

The document is a dataset of the format ``form`` (rule 000052 of STUPA-MAKERS/templates):
the head facts, one section ``fields`` per section of the form, one table per positions
field, the answers of an older form, the decision and the signature rows of the
Antragsart. Each label that is not data of the Antrag comes from the text catalog
(spec 003363). Each value is a text or a value object of the form language; the document
computes nothing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Final

from app.modules.forms.validation import is_computed_amount, with_computed
from app.shared.config_schemas import FormFieldDef
from app.shared.i18n import resolve_i18n
from app.shared.jsonlogic import JsonLogicError, eval_jsonlogic
from app.shared.money import format_money

#: The language of the document: the default language of the platform (spec 003363).
LANG: Final = "de"
#: The prefix of the texts of the document in the text catalog (spec 003363).
TEXTS: Final = "documents.antrag."
#: The header of a document has one line of at most 40 characters.
TITLE_LENGTH: Final = 40
#: A black bar in the place of a value (rule 000071 of STUPA-MAKERS/templates).
REDACTED: Final[dict[str, str]] = {"kind": "redacted"}

#: Field types that the document never shows as an answer: display text, step markers and
#: files. The files show by name in the head.
_NOT_SHOWN: Final[frozenset[str]] = frozenset({"markdown", "section", "file"})
_HEAD_KEYS: Final[frozenset[str]] = frozenset({"title"})
#: An offer whose name is a web address prints as a link (spec 000881).
_WEB_ADDRESS: Final = re.compile(r"^https?://\S+$", re.IGNORECASE)
_SCHEME: Final = re.compile(r"^https?://(www\.)?", re.IGNORECASE)
#: The link text of an offer has at most 40 characters (spec 000881).
LINK_TEXT_LENGTH: Final = 40

type Texts = Mapping[str, str]
type Section = dict[str, Any]


@dataclass(frozen=True, slots=True)
class FormSection:
    """One section of the form: its label and its fields in form order."""

    label: str
    fields: Sequence[FormFieldDef]


@dataclass(frozen=True, slots=True)
class DecisionView:
    """The valid decision as the document shows it.

    Attributes:
        approved_amount: The approved amount, or `None` for "as requested".
        conditions: The conditions of the decision, in order.
        decided_at: When the decision was made.
        gremium_name: The Gremium whose vote made the decision, else `None`.
        result: ``passed`` or ``rejected`` for a decision by a vote, else `None`.
        approved: The decision approves the Antrag, so it has an approved amount.
    """

    approved_amount: Decimal | None
    conditions: Sequence[str]
    decided_at: datetime
    gremium_name: str | None = None
    result: str | None = None
    approved: bool = True


@dataclass(frozen=True, slots=True)
class ApplicationDoc:
    """Everything that the document of an Antrag shows.

    Attributes:
        title: The title of the Antrag (the system title of the form).
        type_name: The name of the Antragsart.
        gremium_name: The Gremium of the Antrag: the correspondent (spec 003325).
        state_label: The current status, or `None` to leave it out (the protocol Anlage).
        received_on: The date of receipt.
        applicant: The name of the applicant, or `None`.
        applicant_email: The e-mail of the applicant, or `None`.
        version: The version number of the answers.
        sections: The form sections with their fields.
        data: The answers.
        context: More variables for `visibleIf` and `compute`, for example `has_budget`.
        currency: The currency of the amounts.
        hidden_keys: Fields that the reader may not read (spec 003347).
        redacted_keys: Fields that show as a black bar (public Anlage).
        redact_applicant: The applicant shows as a black bar.
        files: The names of the attached files.
        decision: The valid decision, or `None`.
        signatures: The signature rows (label, signer) in order (spec 003005).
        full_view: The reader sees each field, so the PDF is the stored document
            (spec 003335, 003347).
    """

    title: str
    type_name: str | None
    gremium_name: str | None
    state_label: str | None
    received_on: date | None
    applicant: str | None
    version: int
    sections: Sequence[FormSection]
    data: Mapping[str, object]
    context: Mapping[str, object] = field(default_factory=dict[str, object])
    currency: str = "EUR"
    applicant_email: str | None = None
    hidden_keys: frozenset[str] = frozenset()
    redacted_keys: frozenset[str] = frozenset()
    redact_applicant: bool = False
    files: Sequence[str] = ()
    decision: DecisionView | None = None
    signatures: Sequence[tuple[str, str]] = ()
    full_view: bool = False


def cut_title(text: str) -> str:
    """A title of at most 40 characters, cut with ``…`` (spec 003346, 003354)."""
    return text if len(text) <= TITLE_LENGTH else text[: TITLE_LENGTH - 1] + "…"


def _t(texts: Texts, key: str) -> str:
    return texts.get(TEXTS + key, key)


def format_day(value: date | str) -> str:
    """Write a date as `TT.MM.JJJJ`. A string that is no ISO day stays as it is."""
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    text = value.strip()[:10]
    parts = text.split("-")
    is_day = len(parts) == 3 and all(p.isdigit() for p in parts)
    return f"{parts[2]}.{parts[1]}.{parts[0]}" if is_day else value


def _money(value: object, currency: str) -> str | None:
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return format_money(amount, currency, LANG) if amount.is_finite() else None


def _plain(texts: Texts, value: object) -> str:
    match value:
        case bool():
            return _t(texts, "yes" if value else "no")
        case float() if value.is_integer():
            return str(int(value))
        case str() | int() | float() | Decimal():
            return str(value)
        case list() | tuple():
            return ", ".join(_plain(texts, v) for v in value)
        case Mapping():
            return ", ".join(f"{k}: {_plain(texts, v)}" for k, v in value.items())
        case _:
            return ""


def is_empty(value: object) -> bool:
    """Tell whether an answer counts as not given. `False` and `0` are answers."""
    match value:
        case None:
            return True
        case str():
            return not value.strip()
        case list() | tuple():
            return not value
        case Mapping():
            return all(is_empty(v) for v in value.values())
        case _:
            return False


def _option(texts: Texts, fdef: FormFieldDef, value: object) -> str:
    label = next(
        (resolve_i18n(o.label, LANG) for o in fdef.options or () if o.value == value), None
    )
    return label or _plain(texts, value)


def _daterange(texts: Texts, value: object) -> str:
    ends = [value.get("from"), value.get("to")] if isinstance(value, Mapping) else []
    days = [format_day(e) for e in ends if isinstance(e, str) and e.strip()]
    return " – ".join(days) if days else _plain(texts, value)


def _percent(value: object) -> str | None:
    if isinstance(value, bool):
        return None
    try:
        num = Decimal(str(value)) * 100
    except InvalidOperation:
        return None
    if not num.is_finite():
        return None
    rounded = num.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP).normalize()
    text = f"{rounded:f}".replace(".", ",")
    return f"{'0' if text == '-0' else text} %"


def format_answer(texts: Texts, fdef: FormFieldDef, value: object, currency: str) -> str:
    """Write one answer as the text that the detail page shows."""
    if fdef.type == "computed":
        shown = "money" if is_computed_amount(fdef) else fdef.display_format
        computed = {"money": _money, "percent": lambda v, _c: _percent(v)}.get(shown or "")
        text = computed(value, currency) if computed is not None else None
        if text is not None:
            return text
    match fdef.type:
        case "date":
            return format_day(value) if isinstance(value, str) else _plain(texts, value)
        case "daterange":
            return _daterange(texts, value)
        case "select" | "gremium_select" | "budget_select":
            return _option(texts, fdef, value)
        case "multiselect":
            items = value if isinstance(value, list) else [value]
            return ", ".join(_option(texts, fdef, v) for v in items)
        case "currency" | "funding":
            return _money(value, currency) or _plain(texts, value)
        case _:
            return _plain(texts, value)


def _visible(fdef: FormFieldDef, ctx: dict[str, object]) -> bool:
    """Evaluate `visibleIf`. An error counts as visible, as in the validation."""
    if fdef.visible_if is None:
        return True
    try:
        return bool(eval_jsonlogic(fdef.visible_if, ctx))
    except JsonLogicError:
        return True


def shown_field(fdef: FormFieldDef, ctx: dict[str, object]) -> bool:
    """Tell if the document shows a field: not the title, no layout field, visible."""
    return fdef.key not in _HEAD_KEYS and fdef.type not in _NOT_SHOWN and _visible(fdef, ctx)


def answer_context(doc: ApplicationDoc) -> dict[str, object]:
    """The context of ``visibleIf`` and the computed values of an Antrag."""
    fields = [f for section in doc.sections for f in section.fields]
    return {**doc.context, **with_computed(fields, doc.data, doc.context)}


def _fields(title: str, rows: Sequence[dict[str, object]]) -> list[Section]:
    return [{"kind": "fields", "title": title, "fields": list(rows)}] if rows else []


def _applicant(doc: ApplicationDoc) -> object:
    """The name, and the e-mail on its own line as a ``mailto:`` link (spec 000881)."""
    email = (doc.applicant_email or "").strip()
    if not email:
        return doc.applicant or None
    text = "\n".join(v for v in (doc.applicant, email) if v)
    return {"kind": "link", "text": text, "link": f"mailto:{email}"}


def _head(doc: ApplicationDoc, texts: Texts) -> list[Section]:
    applicant: object = REDACTED if doc.redact_applicant else _applicant(doc)
    rows: list[tuple[str, object]] = [
        ("subject", doc.title),
        ("type", doc.type_name),
        ("status", doc.state_label),
        ("received", format_day(doc.received_on) if doc.received_on else None),
        ("applicant", applicant),
        ("version", str(doc.version)),
        ("files", ", ".join(doc.files) or None),
    ]
    return _fields(
        _t(texts, "head"),
        [{"label": _t(texts, key), "value": value} for key, value in rows if value],
    )


def _offers(position: Mapping[str, object]) -> list[Mapping[str, object]]:
    raw = position.get("offers")
    return [o for o in raw if isinstance(o, Mapping)] if isinstance(raw, list) else []


def _preferred(position: Mapping[str, object]) -> Decimal:
    offer = next((o for o in _offers(position) if o.get("preferred") is True), None)
    try:
        return Decimal(str(offer.get("value"))) if offer is not None else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


def link_text(address: str) -> str:
    """The text of a link: no scheme, no leading "www.", no closing slash, cut at 40."""
    text = _SCHEME.sub("", address).removesuffix("/")
    return text if len(text) <= LINK_TEXT_LENGTH else f"{text[: LINK_TEXT_LENGTH - 1]}…"


def _offer_cell(texts: Texts, offer: Mapping[str, object]) -> object:
    """The offer cell: a link when the name is a web address (spec 000881).

    The link is a cell object of rule 000055 of STUPA-MAKERS/templates.
    """
    name = str(offer.get("label") or "").strip()
    preferred = f" {_t(texts, 'preferred')}" if offer.get("preferred") else ""
    if _WEB_ADDRESS.match(name):
        return {"text": link_text(name) + preferred, "link": name}
    return name + preferred


def _position_rows(
    texts: Texts, position: Mapping[str, object], currency: str
) -> list[dict[str, object]]:
    label = str(position.get("label") or "")
    return [
        {
            "position": label if n == 0 else "",
            "offer": _offer_cell(texts, o),
            "amount": _money(o.get("value"), currency) or "",
        }
        for n, o in enumerate(_offers(position))
    ] or [{"position": label, "offer": "", "amount": ""}]


def _positions(texts: Texts, label: str, value: object, currency: str) -> Section:
    positions = [p for p in value if isinstance(p, Mapping)] if isinstance(value, list) else []
    total = sum((_preferred(p) for p in positions), Decimal(0))
    return {
        "kind": "table",
        "title": label,
        "columns": [
            {"key": "position", "label": _t(texts, "position")},
            {"key": "offer", "label": _t(texts, "offer")},
            {"key": "amount", "label": _t(texts, "amount"), "align": "right"},
        ],
        "rows": [row for p in positions for row in _position_rows(texts, p, currency)],
        "total": {"label": _t(texts, "total"), "value": format_money(total, currency, LANG)},
    }


def _value(doc: ApplicationDoc, texts: Texts, fdef: FormFieldDef, value: object) -> object:
    if fdef.key in doc.hidden_keys:
        return _t(texts, "notVisible")
    if fdef.key in doc.redacted_keys:
        return REDACTED
    if fdef.type == "textarea" and isinstance(value, str):
        return {"kind": "markdown", "value": value.strip()}
    return format_answer(texts, fdef, value, doc.currency)


def _section(
    doc: ApplicationDoc, texts: Texts, section: FormSection, ctx: dict[str, object]
) -> list[Section]:
    answers = [
        (fdef, value)
        for fdef in section.fields
        if shown_field(fdef, ctx)
        for value in (doc.data.get(fdef.key, ctx.get(fdef.key)),)
        if fdef.key in doc.hidden_keys or not is_empty(value)
    ]
    rows = [
        {"label": resolve_i18n(f.label, LANG) or f.key, "value": _value(doc, texts, f, v)}
        for f, v in answers
        if f.type != "positions" or f.key in doc.hidden_keys or f.key in doc.redacted_keys
    ]
    tables = [
        _positions(texts, resolve_i18n(f.label, LANG) or f.key, v, doc.currency)
        for f, v in answers
        if f.type == "positions" and f.key not in doc.hidden_keys | doc.redacted_keys
    ]
    return [*_fields(section.label, rows), *tables]


def _others(doc: ApplicationDoc, texts: Texts) -> list[Section]:
    known = {f.key for s in doc.sections for f in s.fields} | _HEAD_KEYS | doc.hidden_keys
    rows: list[dict[str, object]] = [
        {
            "label": key,
            "value": REDACTED if key in doc.redacted_keys else _plain(texts, value),
        }
        for key, value in doc.data.items()
        if key not in known and not is_empty(value)
    ]
    return _fields(_t(texts, "others"), rows)


def _decision(doc: ApplicationDoc, texts: Texts) -> list[Section]:
    decision = doc.decision
    if decision is None:
        return []
    amount = (
        _t(texts, "asRequested")
        if decision.approved_amount is None
        else format_money(decision.approved_amount, doc.currency, LANG)
    )
    rows = [
        ("gremium", decision.gremium_name),
        ("decidedAt", format_day(decision.decided_at.date())),
        ("result", _t(texts, decision.result) if decision.result else None),
        ("approvedAmount", amount if decision.approved else None),
        ("conditions", "\n".join(decision.conditions) or None),
    ]
    return _fields(
        _t(texts, "decision"),
        [{"label": _t(texts, key), "value": value} for key, value in rows if value],
    )


def application_data(doc: ApplicationDoc, texts: Texts, title: str | None) -> dict[str, Any]:
    """``data`` of the document of an Antrag (spec 003346).

    ``title`` is the title of the assignment of the Antragsart (spec 003311); without one
    the name of the Antragsart, cut at 40 characters.
    """
    ctx = answer_context(doc)
    return {
        "title": title or cut_title(doc.type_name or doc.title),
        **({"date": doc.received_on.isoformat()} if doc.received_on else {}),
        "sections": [
            *_head(doc, texts),
            *(part for section in doc.sections for part in _section(doc, texts, section, ctx)),
            *_others(doc, texts),
            *_decision(doc, texts),
        ],
        **(
            {"signatures": [{"role": role, "name": name} for role, name in doc.signatures]}
            if doc.signatures
            else {}
        ),
    }
