"""The client of the document service.

(spec 003306) a 422 of the service names the fields. (spec 003307, 003332) the read
answers the facts of a PDF with its metadata and its form fields. (spec 003384) the scan
sends the scan and the dataset as two parts and answers the fields.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from app.modules.document_store.client import (
    DatasetRejected,
    DocumentServiceClient,
    DocumentServiceError,
    build_document_client,
)

_BASE = "http://docs:8080"


@respx.mock
async def test_the_render_answers_the_pdf_or_the_field_errors() -> None:
    route = respx.post(f"{_BASE}/documents")
    route.mock(
        return_value=httpx.Response(
            200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"}
        )
    )
    client = DocumentServiceClient(_BASE)
    assert await client.render({"type": "x"}) == b"%PDF-1.7"
    route.mock(
        return_value=httpx.Response(
            422,
            json={"status": 422, "errors": [{"path": "/data/date", "message": "no date"}, 3]},
        )
    )
    with pytest.raises(DatasetRejected) as rejected:
        await client.render({"type": "x"})
    assert [(e.path, e.message) for e in rejected.value.errors] == [("/data/date", "no date")]
    route.mock(return_value=httpx.Response(200, text="no pdf"))
    with pytest.raises(DocumentServiceError):
        await client.render({"type": "x"})
    route.mock(return_value=httpx.Response(422, text="no json"))
    with pytest.raises(DatasetRejected) as bare:
        await client.render({})
    assert bare.value.errors == ()


@respx.mock
async def test_the_read_answers_the_facts() -> None:
    route = respx.post(f"{_BASE}/documents/read")
    route.mock(
        return_value=httpx.Response(
            200,
            json={
                "source": "markers",
                "type": "VS-FIN-KAS-01",
                "version": "2026-12.1",
                "uri": "https://wf/documents/D-23456789",
                "date": "2026-12-07",
                "signature": "absent",
                "metadata": {"t": "K51sHo9ASje1wpHg06R_aA"},
                "fields": [{"path": "sections/0/values/0", "kind": "text", "value": "x"}],
                "new": 1,
            },
        )
    )
    answer = await DocumentServiceClient(_BASE).read(b"%PDF")
    assert (answer.source, answer.uri, str(answer.read_date)) == (
        "markers",
        "https://wf/documents/D-23456789",
        "2026-12-07",
    )
    assert answer.metadata == {"t": "K51sHo9ASje1wpHg06R_aA"}
    assert [(f.path, f.kind, f.value) for f in answer.fields] == [
        ("sections/0/values/0", "text", "x")
    ]
    assert route.calls.last.request.headers["content-type"] == "application/pdf"
    route.mock(return_value=httpx.Response(400, json={"title": "no pdf"}))
    with pytest.raises(DocumentServiceError) as refused:
        await DocumentServiceClient(_BASE).read(b"x")
    assert refused.value.status == 400
    route.mock(return_value=httpx.Response(200, json={"source": "elsewhere"}))
    with pytest.raises(DocumentServiceError):
        await DocumentServiceClient(_BASE).read(b"x")


def test_no_client_without_the_configuration() -> None:
    from tests.unit.modules.document_store.test_signing import _SEED, _settings

    assert build_document_client(_settings()) is None
    client = build_document_client(
        _settings(
            document_service_url=_BASE,
            document_signing_key=_SEED,
            document_signing_key_name="wf",
        )
    )
    assert client is not None
    assert client.base_url == _BASE


@respx.mock
async def test_the_scan_sends_two_parts_and_answers_the_fields() -> None:
    route = respx.post(f"{_BASE}/documents/scan")
    route.mock(
        return_value=httpx.Response(
            200,
            json={
                "pages": [{"page": 1, "aligned": True}],
                "fields": [
                    {
                        "path": "/signatures/0",
                        "kind": "signature",
                        "page": 1,
                        "state": "read",
                        "filled": True,
                        "value": None,
                        "ink": 0.02,
                        "image": "iVBORw0KGgo=",
                        "later": "ignored",
                    }
                ],
            },
        )
    )
    client = DocumentServiceClient(_BASE)
    answer = await client.scan(b"%PDF-1.7", {"format": "form"})
    body = route.calls.last.request.content
    assert b'name="scan"' in body
    assert b'name="dataset"' in body
    assert b'{"format": "form"}' in body
    assert answer.pages[0].page == 1
    assert answer.fields[0].kind == "signature"
    route.mock(return_value=httpx.Response(422, json={"status": 422}))
    with pytest.raises(DocumentServiceError) as refused:
        await client.scan(b"%PDF-1.7", {})
    assert refused.value.status == 422
    route.mock(return_value=httpx.Response(200, json={"fields": [{"path": 3}]}))
    with pytest.raises(DocumentServiceError):
        await client.scan(b"%PDF-1.7", {})
