"""The content of the document of an Antrag (spec 003346, 003347, 003363).

(spec 003346) the document is a form: the head, a section per section of the form, a
table per positions field, the older answers, the decision and the signature rows.
(spec 003347) a hidden field shows "nicht sichtbar", a redacted one a black bar.
(spec 003363) each label that is no data comes from the text catalog.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.modules.documents.content import (
    LINK_TEXT_LENGTH,
    REDACTED,
    ApplicationDoc,
    DecisionView,
    FormSection,
    application_data,
    cut_title,
    format_answer,
    format_day,
    is_empty,
)
from app.shared.config_schemas import FormFieldDef

_TEXTS = {
    "documents.antrag.head": "Antrag",
    "documents.antrag.subject": "Betreff",
    "documents.antrag.applicant": "Antragsteller*in",
    "documents.antrag.notVisible": "(nicht sichtbar)",
    "documents.antrag.decision": "Beschluss",
    "documents.antrag.result": "Ergebnis",
    "documents.antrag.passed": "angenommen",
    "documents.antrag.yes": "Ja",
    "documents.antrag.no": "Nein",
    "documents.antrag.preferred": "(bevorzugt)",
    "documents.antrag.total": "Summe",
}


def _field(key: str, kind: str, **extra: Any) -> FormFieldDef:
    return FormFieldDef.model_validate({"key": key, "type": kind, "label": {"de": key}, **extra})


def _doc(**changes: Any) -> ApplicationDoc:
    base: dict[str, Any] = {
        "title": "Stifte für die Fachschaft",
        "type_name": "Finanzantrag",
        "gremium_name": "StuPa",
        "state_label": "Eingang",
        "received_on": date(2026, 12, 8),
        "applicant": "Luis Meyer",
        "applicant_email": "luis@example.org",
        "version": 2,
        "sections": (
            FormSection(
                label="Angaben",
                fields=(
                    _field("zweck", "textarea"),
                    _field("iban", "text"),
                    _field("matrikel", "text"),
                    _field("kosten", "positions"),
                ),
            ),
        ),
        "data": {
            "title": "Stifte für die Fachschaft",
            "zweck": " Für das Semester ",
            "iban": "DE00",
            "matrikel": "123",
            "kosten": [
                {
                    "label": "Stifte",
                    "offers": [
                        {"label": "A", "value": 10, "preferred": True},
                        {"label": "B", "value": 12},
                    ],
                }
            ],
            "alt": True,
        },
        "hidden_keys": frozenset({"iban"}),
        "redacted_keys": frozenset({"matrikel"}),
    }
    return ApplicationDoc(**{**base, **changes})


def _section(data: dict[str, Any], title: str) -> dict[str, Any]:
    return next(s for s in data["sections"] if s.get("title") == title)


def test_the_document_has_the_head_the_answers_and_the_older_answers() -> None:
    data = application_data(_doc(), _TEXTS, None)
    assert data["title"] == "Finanzantrag"
    assert data["date"] == "2026-12-08"
    head = {row["label"]: row["value"] for row in _section(data, "Antrag")["fields"]}
    assert head["Betreff"] == "Stifte für die Fachschaft"
    assert head["Antragsteller*in"] == {
        "kind": "link",
        "text": "Luis Meyer\nluis@example.org",
        "link": "mailto:luis@example.org",
    }
    answers = {row["label"]: row["value"] for row in _section(data, "Angaben")["fields"]}
    assert answers["zweck"] == {"kind": "markdown", "value": "Für das Semester"}
    assert answers["iban"] == "(nicht sichtbar)"
    assert answers["matrikel"] == REDACTED
    others = _section(data, "others")["fields"]
    assert others == [{"label": "alt", "value": "Ja"}]
    assert "signatures" not in data


def test_a_positions_field_is_a_table_with_a_total() -> None:
    data = application_data(_doc(hidden_keys=frozenset(), redacted_keys=frozenset()), _TEXTS, "")
    table = next(s for s in data["sections"] if s["kind"] == "table")
    assert [c["key"] for c in table["columns"]] == ["position", "offer", "amount"]
    assert table["rows"][0]["offer"] == "A (bevorzugt)"
    assert table["rows"][1]["position"] == ""
    assert table["total"]["label"] == "Summe"
    assert table["total"]["value"].startswith("10,00")


def test_an_offer_named_by_a_web_address_is_a_link() -> None:
    long = "https://www.wir-machen-druck.de/plakat-din-a3-hoch-297-x-420-mm-einseitig.html"
    kosten = [
        {
            "label": "Plakate",
            "offers": [
                {"label": "https://www.flyeralarm.com/", "value": 15, "preferred": True},
                {"label": f" {long} ", "value": 16},
                {"label": "Druckzentrum, siehe https://example.org", "value": 8},
                {"label": "ftp://example.org/a", "value": 9},
            ],
        }
    ]
    doc = _doc(data={**_doc().data, "kosten": kosten}, hidden_keys=frozenset())
    data = application_data(doc, _TEXTS, "")
    table = next(s for s in data["sections"] if s["kind"] == "table")
    offers = [row["offer"] for row in table["rows"]]
    assert offers[0] == {
        "text": "flyeralarm.com (bevorzugt)",
        "link": "https://www.flyeralarm.com/",
    }
    assert offers[1] == {"text": "wir-machen-druck.de/plakat-din-a3-hoch-…", "link": long}
    assert len(offers[1]["text"]) == LINK_TEXT_LENGTH
    assert offers[2] == "Druckzentrum, siehe https://example.org"
    assert offers[3] == "ftp://example.org/a"


def test_an_applicant_without_an_e_mail_has_no_link() -> None:
    def head(doc: ApplicationDoc) -> object:
        rows = _section(application_data(doc, _TEXTS, None), "Antrag")["fields"]
        return next((r["value"] for r in rows if r["label"] == "Antragsteller*in"), None)

    assert head(_doc(applicant_email=None)) == "Luis Meyer"
    assert head(_doc(applicant=None, applicant_email=" a@b.de ")) == {
        "kind": "link",
        "text": "a@b.de",
        "link": "mailto:a@b.de",
    }
    assert head(_doc(applicant=None, applicant_email=None)) is None


def test_a_title_of_the_assignment_wins_and_a_long_name_is_cut() -> None:
    assert application_data(_doc(), _TEXTS, "Auslagen")["title"] == "Auslagen"
    named = application_data(_doc(type_name="y" * 60), _TEXTS, None)["title"]
    assert named == cut_title("y" * 60)
    assert len(named) == 40
    assert application_data(_doc(type_name=None), _TEXTS, None)["title"] == cut_title(
        "Stifte für die Fachschaft"
    )
    long = cut_title("x" * 50)
    assert len(long) == 40
    assert long.endswith("…")


def test_the_decision_and_the_signature_rows() -> None:
    decision = DecisionView(
        approved_amount=Decimal("8.5"),
        conditions=("Belege einreichen",),
        decided_at=datetime(2026, 12, 9, 10, tzinfo=UTC),
        gremium_name="StuPa",
        result="passed",
    )
    data = application_data(
        _doc(decision=decision, signatures=(("Vorsitz", "Ada"),), redact_applicant=True),
        _TEXTS,
        None,
    )
    rows = {row["label"]: row["value"] for row in _section(data, "Beschluss")["fields"]}
    assert rows["Ergebnis"] == "angenommen"
    assert rows["conditions"] == "Belege einreichen"
    assert data["signatures"] == [{"role": "Vorsitz", "name": "Ada"}]
    head = {row["label"]: row["value"] for row in _section(data, "Antrag")["fields"]}
    assert head["Antragsteller*in"] == REDACTED


def test_answers_are_written_as_the_detail_page_writes_them() -> None:
    assert format_answer(_TEXTS, _field("d", "date"), "2026-12-08", "EUR") == "08.12.2026"
    span = format_answer(
        _TEXTS, _field("r", "daterange"), {"from": "2026-12-01", "to": "2026-12-03"}, "EUR"
    )
    assert span == "01.12.2026 – 03.12.2026"
    options = [{"value": "a", "label": {"de": "Alpha"}}, {"value": "b", "label": {"de": "Beta"}}]
    assert format_answer(_TEXTS, _field("s", "select", options=options), "a", "EUR") == "Alpha"
    assert (
        format_answer(_TEXTS, _field("m", "multiselect", options=options), ["a", "b"], "EUR")
        == "Alpha, Beta"
    )
    assert format_answer(_TEXTS, _field("c", "currency"), 3, "EUR").startswith("3,00")
    assert format_answer(_TEXTS, _field("c", "currency"), "x", "EUR") == "x"
    assert format_answer(_TEXTS, _field("t", "text"), 2.0, "EUR") == "2"
    assert format_answer(_TEXTS, _field("t", "text"), {"a": False}, "EUR") == "a: Nein"
    assert format_day("kein Tag") == "kein Tag"


def test_empty_answers() -> None:
    assert is_empty(None)
    assert is_empty("  ")
    assert is_empty([])
    assert is_empty({"a": ""})
    assert not is_empty(False)
    assert not is_empty(0)
