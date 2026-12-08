"""The client of the document service and the catalog cache.

(spec 003305) the catalog comes from ``GET /documents`` and stays for one hour; without
the service the last answer stays, without any answer the read fails. (spec 003306) a 422
of the service names the fields. (spec 003307) the read answers the facts of a PDF.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from app.modules.document_store.catalog import CATALOG_TTL_SECONDS, CatalogCache
from app.modules.document_store.client import (
    DatasetRejected,
    DocumentServiceClient,
    DocumentServiceError,
    build_document_client,
)
from app.shared.errors import ServiceUnavailableError

_BASE = "http://docs:8080"
_CATALOG = {
    "fallback": {"schema": {"type": "object", "title": "Fallback-Dokument"}},
    "types": [
        {
            "number": "VS-FIN-KAS-01",
            "title": "Ausgabe Handkasse",
            "newest": "2027-01.2",
            "editions": [
                {"edition": "2027-01.2", "schema": {"type": "object", "title": "neu"}},
                {"edition": "2026-12.1", "schema": {"type": "object"}},
            ],
        },
    ],
    "extra": "ignored",
}


@respx.mock
async def test_the_catalog_reads_types_editions_and_the_fallback() -> None:
    respx.get(f"{_BASE}/documents").mock(return_value=httpx.Response(200, json=_CATALOG))
    catalog = await DocumentServiceClient(_BASE).catalog()
    kas = catalog.find("VS-FIN-KAS-01")
    assert kas is not None
    assert kas.newest == "2027-01.2"
    assert catalog.has("VS-FIN-KAS-01", "2026-12.1")
    assert not catalog.has("VS-FIN-KAS-01", "2025-01.1")
    assert catalog.fallback is not None
    assert catalog.fallback.json_schema["title"] == "Fallback-Dokument"
    assert catalog.find("VS-XXX-YYY-01") is None


@respx.mock
async def test_a_wrong_catalog_and_an_error_are_service_errors() -> None:
    route = respx.get(f"{_BASE}/documents")
    route.mock(return_value=httpx.Response(200, json={"types": "no"}))
    with pytest.raises(DocumentServiceError):
        await DocumentServiceClient(_BASE).catalog()
    route.mock(return_value=httpx.Response(500, json={"title": "boom"}))
    with pytest.raises(DocumentServiceError) as error:
        await DocumentServiceClient(_BASE).catalog()
    assert error.value.status == 500
    route.mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(DocumentServiceError) as down:
        await DocumentServiceClient(_BASE).catalog()
    assert down.value.status is None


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
    assert route.calls.last.request.headers["content-type"] == "application/pdf"
    route.mock(return_value=httpx.Response(400, json={"title": "no pdf"}))
    with pytest.raises(DocumentServiceError) as refused:
        await DocumentServiceClient(_BASE).read(b"x")
    assert refused.value.status == 400
    route.mock(return_value=httpx.Response(200, json={"source": "elsewhere"}))
    with pytest.raises(DocumentServiceError):
        await DocumentServiceClient(_BASE).read(b"x")


@respx.mock
async def test_the_cache_keeps_the_catalog_for_one_hour() -> None:
    route = respx.get(f"{_BASE}/documents")
    route.mock(side_effect=httpx.ConnectError("down"))
    cache = CatalogCache()
    client = DocumentServiceClient(_BASE)
    with pytest.raises(ServiceUnavailableError) as none:
        await cache.get(client, now=0.0)
    assert none.value.code == "documents_service_unavailable"
    route.mock(return_value=httpx.Response(200, json=_CATALOG))
    first = await cache.get(client, now=10.0)
    route.mock(side_effect=httpx.ConnectError("down"))
    assert await cache.get(client, now=20.0) is first
    assert await cache.get(client, now=10.0 + CATALOG_TTL_SECONDS + 1) is first
    assert route.call_count == 3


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
