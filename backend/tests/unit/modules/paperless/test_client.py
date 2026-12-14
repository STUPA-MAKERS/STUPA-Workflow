"""Unit tests of the Paperless client against a fake instance.

(spec 002513) each call carries the token of the connection.
(spec 002522) the client only reads: each call uses the method GET, except the marks of
the scan import. (spec 003461, 003463, 003464, 003466) the tags, the inbox, the original,
the marks and the write right of the scan import.
(spec 002527, 002528, 002529) the search and the download of the insert.
(spec 002514) the client calls only a host of the allowlist and follows no
redirect. (spec 002515) an error carries a cause code and no text.
"""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from app.modules.paperless.client import (
    SEARCH_LIMIT,
    SEARCH_TIMEOUT_SECONDS,
    DocumentHit,
    PaperlessClient,
    PaperlessError,
    address_allowed,
    document_url,
    normalize_url,
)
from tests._support.paperless_fakes import BASE_URL, HOST, TOKEN, FakePaperless


def _answering(response: httpx.Response) -> PaperlessClient:
    return PaperlessClient(
        base_url=BASE_URL,
        token=TOKEN,
        allowlist=(HOST,),
        client_factory=lambda _t: httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _request: response)
        ),
    )


def _raising(error: Exception) -> PaperlessClient:
    def _raise(request: httpx.Request) -> httpx.Response:
        raise error

    return PaperlessClient(
        base_url=BASE_URL,
        token=TOKEN,
        allowlist=(HOST,),
        client_factory=lambda _t: httpx.AsyncClient(transport=httpx.MockTransport(_raise)),
    )


@pytest.mark.parametrize(
    ("url", "allowlist", "allowed"),
    [
        ("https://paperless.test", ["paperless.test"], True),
        ("http://PAPERLESS.test:8000/dms", [" Paperless.Test "], True),
        ("http://paperless.test:8000", ["paperless.test:8000"], True),
        ("https://other.test", ["paperless.test"], False),
        ("https://paperless.test", [], False),
        ("https://paperless.test", [" "], False),
        ("ftp://paperless.test", ["paperless.test"], False),
        ("https://user@paperless.test", ["paperless.test"], False),
        ("paperless.test", ["paperless.test"], False),
    ],
)
def test_address_allowed(url: str, allowlist: list[str], allowed: bool) -> None:
    assert address_allowed(url, allowlist) is allowed


def test_normalize_url_and_document_url() -> None:
    assert normalize_url(" https://paperless.test/dms/ ") == "https://paperless.test/dms"
    assert document_url(BASE_URL, 12) == "https://paperless.test/documents/12/details"


async def test_each_request_carries_the_token_and_only_reads() -> None:
    fake = FakePaperless()
    fake.documents[5] = {
        "id": 5,
        "title": "Rechnung",
        "created": "2026-10-30",
        "document_type": None,
        "tags": [],
        "custom_fields": [],
    }
    fake.files[5] = b"%PDF-1.7"
    client = fake.client()
    await client.check()
    await client.search("Rechnung")
    assert await client.title(5) == "Rechnung"
    await client.download(5, 1_000_000)

    assert {r.headers["Authorization"] for r in fake.requests} == {f"Token {TOKEN}"}
    assert {r.method for r in fake.requests} == {"GET"}
    assert {r.url.host for r in fake.requests} == {HOST}


async def test_a_host_outside_the_allowlist_gets_no_request() -> None:
    fake = FakePaperless()
    with pytest.raises(PaperlessError) as exc:
        await fake.client(allowlist=("other.test",)).check()
    assert exc.value.code == "blocked"
    assert fake.requests == []


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (httpx.Response(302, headers={"location": "https://evil.test"}), "redirect"),
        (httpx.Response(401, json={}), "unauthorized"),
        (httpx.Response(403, json={}), "unauthorized"),
        (httpx.Response(500, json={}), "status"),
        (httpx.Response(200, text="<html>"), "format"),
        (httpx.Response(200, json=[1]), "format"),
    ],
)
async def test_an_error_answer_is_a_cause_code(response: httpx.Response, code: str) -> None:
    with pytest.raises(PaperlessError) as exc:
        await _answering(response).check()
    assert exc.value.code == code
    assert TOKEN not in str(exc.value)


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (httpx.ReadTimeout("slow"), "timeout"),
        (httpx.ConnectError("refused"), "unreachable"),
    ],
)
async def test_a_transport_error_is_a_cause_code(error: Exception, code: str) -> None:
    with pytest.raises(PaperlessError) as exc:
        await _raising(error).check(1.0)
    assert exc.value.code == code


async def test_document_read_needs_an_object() -> None:
    with pytest.raises(PaperlessError) as exc:
        await _answering(httpx.Response(200, json=[])).title(1)
    assert exc.value.code == "format"


def _document(fake: FakePaperless, document_id: int, title: str, type_id: int | None) -> None:
    fake.documents[document_id] = {
        "id": document_id,
        "title": title,
        "created": "2031-05-02T00:00:00+02:00",
        "document_type": type_id,
        "tags": [],
        "custom_fields": [],
    }


async def test_search_answers_the_hits_with_the_type_name_and_the_date() -> None:
    """(spec 002534): a hit has the title, the document type and the date."""
    fake = FakePaperless()
    fake.names["document_types"]["Angebot"] = 7
    _document(fake, 100, "Angebot Beamer", 7)
    _document(fake, 101, "Bescheid", None)

    hits = await fake.client().search("  beamer ")

    assert hits == [
        DocumentHit(
            document_id=100,
            title="Angebot Beamer",
            document_type="Angebot",
            created=date(2031, 5, 2),
        )
    ]
    search = fake.requests[0]
    assert search.url.params["query"] == "beamer"
    assert search.url.params["page_size"] == str(SEARCH_LIMIT)
    assert "ordering" not in search.url.params
    assert search.extensions["timeout"]["read"] == SEARCH_TIMEOUT_SECONDS


async def test_search_without_a_query_answers_the_newest_documents() -> None:
    fake = FakePaperless()
    _document(fake, 100, "Alt", None)
    _document(fake, 101, "Neu", None)

    hits = await fake.client().search("")

    assert [hit.title for hit in hits] == ["Neu", "Alt"]
    assert [hit.document_type for hit in hits] == [None, None]
    assert fake.requests[0].url.params["ordering"] == "-added"
    assert "query" not in fake.requests[0].url.params
    assert len(fake.requests) == 1


async def test_search_refuses_an_answer_that_is_no_list() -> None:
    client = _answering(httpx.Response(200, json={"detail": "x"}))
    with pytest.raises(PaperlessError) as error:
        await client.search("x")
    assert error.value.code == "format"


async def test_search_reads_a_date_only_from_a_date_text() -> None:
    fake = FakePaperless()
    _document(fake, 100, "Ohne Datum", None)
    fake.documents[100]["created"] = "gestern"
    _document(fake, 101, "Kein Text", None)
    fake.documents[101]["created"] = None
    assert [hit.created for hit in await fake.client().search("")] == [None, None]


async def test_search_times_out_with_a_cause_code() -> None:
    """(spec 002529): a Paperless that does not answer in time is a failure of the search."""
    client = _raising(httpx.ReadTimeout("slow"))
    with pytest.raises(PaperlessError) as error:
        await client.search("x")
    assert error.value.code == "timeout"


async def test_download_answers_the_pdf_and_refuses_a_file_over_the_limit() -> None:
    """(spec 002528): the copy is the PDF version of the document."""
    fake = FakePaperless()
    _document(fake, 100, "Angebot", None)
    fake.files[100] = b"%PDF-1.7 angebot"
    client = fake.client()

    assert await client.title(100) == "Angebot"
    assert await client.download(100, 100) == b"%PDF-1.7 angebot"
    assert fake.requests[-1].url.path == "/api/documents/100/download/"
    assert fake.requests[-1].headers["authorization"] == f"Token {TOKEN}"
    with pytest.raises(PaperlessError) as error:
        await client.download(100, 5)
    assert error.value.code == "too_large"


async def test_download_accepts_any_type_because_paperless_refuses_a_pdf_accept() -> None:
    """(spec 002528): Paperless answers 406 to ``Accept: application/pdf`` on the download route."""
    fake = FakePaperless()
    _document(fake, 3178, "Rechnung", None)
    fake.files[3178] = b"%PDF-1.7 rechnung"

    assert await fake.client().download(3178, 100) == b"%PDF-1.7 rechnung"
    assert fake.requests[-1].headers["accept"] == "*/*"


@pytest.mark.parametrize(
    ("accept", "status"), [("application/pdf", 406), ("*/*", 200), ("application/json", 200)]
)
def test_the_fake_download_checks_accept_like_paperless(accept: str, status: int) -> None:
    fake = FakePaperless()
    fake.files[1] = b"%PDF-1.7"
    request = httpx.Request(
        "GET", f"{BASE_URL}/api/documents/1/download/", headers={"Accept": accept}
    )
    assert fake.handle(request).status_code == status


async def test_a_refused_download_is_a_cause_code() -> None:
    with pytest.raises(PaperlessError) as error:
        await _answering(httpx.Response(406, json={"detail": "x"})).download(1, 100)
    assert error.value.code == "status"


async def test_the_scan_import_reads_with_get_and_marks_only_with_tag_and_note() -> None:
    fake = FakePaperless()
    fake.names["tags"] = {"Workflow": 1, "Workflow-Übernommen": 2, "Abgelehnt": 3}
    for number, tags in ((7, [1]), (8, [1, 2]), (9, [1]), (10, [4])):
        fake.documents[number] = {"id": number, "title": str(number), "tags": tags}
    fake.originals[9] = b"%PDF-1.7 original"
    client = fake.client()

    assert [tag.name for tag in await client.tags()] == [
        "Abgelehnt",
        "Workflow",
        "Workflow-Übernommen",
    ]
    assert await client.can_write() is True
    assert await client.inbox(1, [2, 3], {7}, 20) == [9]
    assert await client.inbox(1, [2, 3], set(), 1) == [9]
    assert await client.original(9, 1_000) == b"%PDF-1.7 original"
    await client.add_tag(9, 3)
    await client.add_note(9, "document_not_recognized: no_revision")

    assert fake.documents[9]["tags"] == [1, 3]
    assert fake.notes[9] == ["document_not_recognized: no_revision"]
    writes = [(r.method, r.url.path) for r in fake.requests if r.method != "GET"]
    assert writes == [
        ("POST", "/api/documents/bulk_edit/"),
        ("POST", "/api/documents/9/notes/"),
    ]
    assert not any(r.url.path == "/api/tags/" and r.method != "GET" for r in fake.requests)


async def test_an_account_without_the_write_rights_cannot_write() -> None:
    fake = FakePaperless(permissions=["documents.view_document"])
    assert await fake.client().can_write() is False


async def test_a_too_large_original_is_refused() -> None:
    fake = FakePaperless()
    fake.documents[3] = {"id": 3, "title": "x", "tags": []}
    fake.originals[3] = b"x" * 20
    with pytest.raises(PaperlessError) as exc:
        await fake.client().original(3, 10)
    assert exc.value.code == "too_large"
