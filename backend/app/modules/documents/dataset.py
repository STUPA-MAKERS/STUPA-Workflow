"""The ``data`` of a document from an Antrag (spec 003311, 003312).

The view of an Antrag is what the reader sees of it: ``application`` holds its fields,
``answers`` the answers of its form without the fields that the reader may not read. A
mapping reads both with JsonLogic (``{"var": "answers.title"}``). The form of an
Antragsart has its own mapping; without one the Antrag fills the fallback type of the
catalog: its answers as sections of fields (spec 003311).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.modules.document_store.client import Catalog
from app.modules.document_store.mapping import fill
from app.modules.document_store.models import DocumentMapping
from app.modules.document_store.recommended import form_of
from app.modules.documents.application_markdown import ApplicationDoc, DecisionView
from app.modules.documents.fallback import application_fallback
from app.shared.errors import ValidationProblem


@dataclass(frozen=True, slots=True)
class Filled:
    """The type, the edition and the ``data`` of a document; no type is the fallback."""

    doc_type: str | None
    edition: str | None
    data: dict[str, Any]


def _amount(value: Decimal | None) -> str | None:
    return None if value is None else f"{value:.2f}"


def _decision(decision: DecisionView | None) -> dict[str, Any] | None:
    if decision is None:
        return None
    return {
        "approved": decision.approved,
        "approvedAmount": _amount(decision.approved_amount),
        "conditions": list(decision.conditions),
        "decidedAt": decision.decided_at.isoformat(),
        "gremium": decision.gremium_name,
        "result": decision.result,
    }


def answers_of(doc: ApplicationDoc) -> dict[str, Any]:
    """The answers that the reader may read."""
    return {key: value for key, value in doc.data.items() if key not in doc.hidden_keys}


def application_view(doc: ApplicationDoc) -> dict[str, Any]:
    """The view of an Antrag that a mapping reads (spec 003312)."""
    return {
        "application": {
            "title": doc.title,
            "type": doc.type_name,
            "gremium": doc.gremium_name,
            "status": doc.state_label,
            "receivedOn": doc.received_on.isoformat() if doc.received_on else None,
            "applicant": None if doc.redact_applicant else doc.applicant,
            "applicantEmail": None if doc.redact_applicant else doc.applicant_email,
            "version": doc.version,
            "currency": doc.currency,
            "files": list(doc.files),
            "decision": _decision(doc.decision),
        },
        "answers": answers_of(doc),
    }


def application_data(
    doc: ApplicationDoc, form_mapping: DocumentMapping | None, catalog: Catalog
) -> Filled:
    """The document of an Antrag: its form mapping, else the fallback document (spec 003311).

    Raises:
        ValidationProblem: ``document_type_unknown`` when the catalog has no fallback.
    """
    if form_mapping is not None:
        edition = catalog.edition(form_mapping.doc_type, form_mapping.edition)
        return Filled(
            form_mapping.doc_type,
            form_mapping.edition,
            fill(
                form_mapping.fields,
                application_view(doc),
                form_of(edition.recommended if edition else None),
            ),
        )
    if catalog.fallback is None:
        raise ValidationProblem(
            "The catalog has no fallback document.",
            code="document_type_unknown",
            errors=[{"field": "type", "msg": "document_type_unknown"}],
        )
    return Filled(None, None, application_fallback(doc))
