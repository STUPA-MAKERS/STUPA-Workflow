"""The Antrag as the fallback document of the document service (spec 003311, 003315).

The fallback document (rule 000050 of STUPA-MAKERS/templates) has no type. Its ``data``
holds a title, a date, sections and signature fields. The Antrag gives the same content
as its PDF so far: the head data, one section of fields per section of the form, the
Kostenaufstellung as a table, the answers of an older form version, the decision and the
signature rows of its Antragsart. Each value is a text; the document computes nothing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from app.modules.documents.application_markdown import (
    LANG,
    NOT_VISIBLE,
    ApplicationDoc,
    FormSection,
    answer_context,
    format_answer,
    format_day,
    is_empty,
    shown_field,
)
from app.shared.config_schemas import FormFieldDef
from app.shared.i18n import resolve_i18n
from app.shared.money import format_money

#: The fallback title has one line in the header: at most 40 characters.
TITLE_LENGTH: Final = 40
#: A redacted answer of the fallback document.
REDACTED: Final = "████"

Field = dict[str, str | None]
Section = dict[str, Any]


def _title(doc: ApplicationDoc) -> str:
    title = doc.title or "Antrag"
    return title if len(title) <= TITLE_LENGTH else title[: TITLE_LENGTH - 1] + "…"


def _field(label: str, value: str | None) -> Field:
    return {"label": label, "value": value}


def _fields(title: str, rows: Sequence[Field]) -> list[Section]:
    return [{"kind": "fields", "title": title, "fields": list(rows)}] if rows else []


def _head(doc: ApplicationDoc) -> list[Section]:
    applicant = (
        REDACTED
        if doc.redact_applicant
        else ", ".join(v for v in (doc.applicant, doc.applicant_email) if v) or None
    )
    rows = [
        ("Antragsart", doc.type_name),
        ("Status", doc.state_label),
        ("Eingang", format_day(doc.received_on) if doc.received_on else None),
        ("Antragsteller", applicant),
        ("Version", str(doc.version)),
        ("Anhänge", ", ".join(doc.files) or None),
    ]
    return _fields("Antrag", [_field(label, value) for label, value in rows if value])


def _money(value: object, currency: str) -> str:
    try:
        return format_money(Decimal(str(value)), currency, LANG)
    except InvalidOperation:
        return str(value)


def _offers(position: Mapping[str, object]) -> list[Mapping[str, object]]:
    raw = position.get("offers")
    return [o for o in raw if isinstance(o, Mapping)] if isinstance(raw, list) else []


def _preferred(position: Mapping[str, object]) -> Decimal:
    offer = next((o for o in _offers(position) if o.get("preferred") is True), None)
    try:
        return Decimal(str(offer.get("value"))) if offer is not None else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


def _position_rows(position: Mapping[str, object], currency: str) -> list[dict[str, str]]:
    label = str(position.get("label") or "")
    offers = _offers(position)
    return [
        {
            "position": label if n == 0 else "",
            "offer": str(o.get("label") or "") + (" (bevorzugt)" if o.get("preferred") else ""),
            "amount": _money(o.get("value"), currency) if o.get("value") is not None else "",
        }
        for n, o in enumerate(offers)
    ] or [{"position": label, "offer": "—", "amount": ""}]


def _positions(label: str, value: object, currency: str) -> Section:
    positions = [p for p in value if isinstance(p, Mapping)] if isinstance(value, list) else []
    total = sum((_preferred(p) for p in positions), Decimal(0))
    return {
        "kind": "table",
        "title": label,
        "columns": [
            {"key": "position", "label": "Position"},
            {"key": "offer", "label": "Angebot"},
            {"key": "amount", "label": "Betrag", "align": "right"},
        ],
        "rows": [row for p in positions for row in _position_rows(p, currency)],
        "total": {"label": "Summe", "value": format_money(total, currency, LANG)},
    }


def _value(doc: ApplicationDoc, fdef: FormFieldDef, value: object) -> str:
    if fdef.key in doc.hidden_keys:
        return NOT_VISIBLE
    if fdef.key in doc.redacted_keys:
        return REDACTED
    return format_answer(fdef, value, doc.currency)


def _section(doc: ApplicationDoc, section: FormSection, ctx: dict[str, object]) -> list[Section]:
    answers = [
        (fdef, value)
        for fdef in section.fields
        if shown_field(fdef, ctx)
        for value in (doc.data.get(fdef.key, ctx.get(fdef.key)),)
        if fdef.key in doc.hidden_keys or not is_empty(value)
    ]
    rows = [
        _field(resolve_i18n(f.label, LANG) or f.key, _value(doc, f, v))
        for f, v in answers
        if f.type != "positions" or f.key in doc.hidden_keys
    ]
    tables = [
        _positions(resolve_i18n(f.label, LANG) or f.key, v, doc.currency)
        for f, v in answers
        if f.type == "positions" and f.key not in doc.hidden_keys
    ]
    return [*_fields(section.label, rows), *tables]


def _others(doc: ApplicationDoc) -> list[Section]:
    known = {f.key for s in doc.sections for f in s.fields} | {"title"} | doc.hidden_keys
    rows = [
        _field(key, REDACTED if key in doc.redacted_keys else str(value))
        for key, value in doc.data.items()
        if key not in known and not is_empty(value)
    ]
    return _fields("Weitere Angaben", rows)


def _decision(doc: ApplicationDoc) -> list[Section]:
    decision = doc.decision
    if decision is None:
        return []
    amount = (
        "wie beantragt"
        if decision.approved_amount is None
        else format_money(decision.approved_amount, doc.currency, LANG)
    )
    rows = [
        ("Gremium", decision.gremium_name),
        ("Beschlossen am", format_day(decision.decided_at.date())),
        ("Ergebnis", decision.result),
        ("Bewilligter Betrag", amount if decision.approved else None),
        ("Auflagen", "\n".join(decision.conditions) or None),
    ]
    return _fields("Beschluss", [_field(label, value) for label, value in rows if value])


def application_fallback(doc: ApplicationDoc) -> dict[str, Any]:
    """The ``data`` of the fallback document of an Antrag (spec 003311)."""
    ctx = answer_context(doc)
    return {
        "title": _title(doc),
        **({"date": doc.received_on.isoformat()} if doc.received_on else {}),
        "sections": [
            *_head(doc),
            *(part for section in doc.sections for part in _section(doc, section, ctx)),
            *_others(doc),
            *_decision(doc),
        ],
        **(
            {"signatures": [{"role": role, "name": name} for role, name in doc.signatures]}
            if doc.signatures
            else {}
        ),
    }
