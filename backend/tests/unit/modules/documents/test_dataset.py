"""The ``data`` of the document of an Antrag (spec 003311, 003312).

(spec 003311) without a form mapping the Antrag fills the fallback document with the
answers that the reader may read; with one it fills the chosen type. (spec 003312) the view holds
the fields of the Antrag and its answers.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.modules.document_store.client import Catalog
from app.modules.document_store.models import DocumentMapping
from app.modules.documents.application_markdown import ApplicationDoc
from app.modules.documents.dataset import application_data, application_view
from app.shared.errors import ValidationProblem

_CATALOG = Catalog.model_validate(
    {
        "fallback": {"schema": {"type": "object"}},
        "types": [
            {
                "number": "VS-FIN-KAS-01",
                "title": "Kasse",
                "newest": "2026-12.1",
                "editions": [{"edition": "2026-12.1", "schema": {}}],
            },
        ],
    }
)
_DOC = ApplicationDoc(
    title="Stifte",
    type_name="Finanzantrag",
    gremium_name="StuPa",
    state_label="Eingang",
    received_on=date(2026, 12, 8),
    applicant="Luis Meyer",
    applicant_email="luis@example.org",
    version=2,
    sections=(),
    data={"title": "Stifte", "betrag": 12.5, "iban": "DE00"},
    hidden_keys=frozenset({"iban"}),
)


def test_the_view_holds_the_fields_and_the_readable_answers() -> None:
    view = application_view(_DOC)
    assert view["answers"] == {"title": "Stifte", "betrag": 12.5}
    assert view["application"]["receivedOn"] == "2026-12-08"
    assert view["application"]["applicant"] == "Luis Meyer"


def test_without_a_form_mapping_the_fallback_document_takes_the_answers() -> None:
    filled = application_data(_DOC, None, _CATALOG)
    assert (filled.doc_type, filled.edition) == (None, None)
    assert filled.data["title"] == "Stifte"
    assert filled.data["date"] == "2026-12-08"
    head = filled.data["sections"][0]
    assert head["kind"] == "fields"
    assert {"label": "Antragsart", "value": "Finanzantrag"} in head["fields"]
    others = filled.data["sections"][-1]
    assert others["fields"] == [{"label": "betrag", "value": "12.5"}]
    assert "signatures" not in filled.data


def test_a_form_mapping_fills_the_chosen_type() -> None:
    mapping = DocumentMapping(
        doc_type="VS-FIN-KAS-01",
        edition="2026-12.1",
        fields={"zweck": {"var": "answers.title"}, "von": {"var": "application.applicant"}},
    )
    filled = application_data(_DOC, mapping, _CATALOG)
    assert (filled.doc_type, filled.edition) == ("VS-FIN-KAS-01", "2026-12.1")
    assert filled.data == {"zweck": "Stifte", "von": "Luis Meyer"}


def test_without_a_fallback_type_the_catalog_refuses() -> None:
    bare = Catalog.model_validate({"types": []})
    assert bare.fallback is None
    with pytest.raises(ValidationProblem) as refused:
        application_data(_DOC, None, bare)
    assert refused.value.code == "document_type_unknown"
