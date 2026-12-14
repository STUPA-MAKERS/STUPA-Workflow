"""The HTTP client of the Paperless-ngx REST API.

Each call carries the token of the connection (spec 002513). The
client checks the host of the address against the deploy setting
`PAPERLESS_HOST_ALLOWLIST` before each call and follows no redirect
(spec 002514), so a changed list also stops a stored address. The client
only reads: each call uses the method GET, except the two marks of the scan import,
`add_tag` and `add_note` (spec 002522, 003464).

`search` and `download` serve the insert from Paperless ((spec 002527),
002528). `search` has a time limit of 5 seconds (spec 002529).
`search` and `document` serve the links to Paperless documents
((spec 002765), 002766).

A failure is a `PaperlessError` with a short cause code and never the text of an
exception or of an answer, because such a text can hold the token or an internal address
(spec 002515).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from app.shared.ssrf import host_allowed

#: The causes of a failed call. `blocked`: the host is not in the allowlist.
#: `unauthorized`: Paperless refuses the token. `status`: another error answer.
#: `format`: an answer that is not the JSON of the API. `too_large`: a file over the
#: size limit of the caller.
ErrorCode = Literal[
    "blocked",
    "timeout",
    "unreachable",
    "redirect",
    "unauthorized",
    "status",
    "format",
    "too_large",
]

TIMEOUT_SECONDS = 20.0

#: The time limit of the search of the insert (spec 002529).
SEARCH_TIMEOUT_SECONDS = 5.0

#: The most hits of one search.
SEARCH_LIMIT = 20

#: The rows of one page of a list of the scan import.
IMPORT_PAGE_SIZE = 100

#: The most pages that one run of the scan import reads (spec 003462).
IMPORT_MAX_PAGES = 10

#: The rights that the marks of the scan import need (spec 003466).
WRITE_RIGHTS = frozenset({"change_document", "add_note"})


class PaperlessError(Exception):
    """A call to Paperless failed. ``code`` is the short cause."""

    def __init__(self, code: ErrorCode) -> None:
        """Keep the cause code."""
        super().__init__(code)
        self.code: ErrorCode = code


def normalize_url(url: str) -> str:
    """Trim the address and drop the slash at its end."""
    return url.strip().rstrip("/")


def address_allowed(url: str, allowlist: Sequence[str]) -> bool:
    """Tell whether the address is `http` or `https` and its host is in the allowlist.

    An entry of the list is a host name, or a host name with a port
    (`app.shared.ssrf.host_allowed`). An empty list allows no address.
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme.lower() not in ("http", "https") or not host or parts.username:
        return False
    return host_allowed(host, parts.port, allowlist)


@dataclass(frozen=True, slots=True)
class Tag:
    """One tag of Paperless: its id and its name (spec 003461)."""

    id: int
    name: str


@dataclass(frozen=True, slots=True)
class DocumentHit:
    """One document of a search: its number, title, type name and date."""

    document_id: int
    title: str
    document_type: str | None = None
    created: date | None = None


def _date(value: object) -> date | None:
    """Read the day of a date or of a timestamp that Paperless gives as text."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _client(timeout_seconds: float) -> httpx.AsyncClient:  # pragma: no cover - real HTTP
    return httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(timeout_seconds))


def _int(value: object) -> int | None:
    """Read a number that Paperless gives as a number or as a string of digits."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return int(value) if isinstance(value, str) and value.isdigit() else None


@dataclass(frozen=True, slots=True)
class PaperlessClient:
    """Speak to one Paperless-ngx instance with the token of the connection.

    A test injects the HTTP client factory.
    """

    base_url: str
    token: str
    allowlist: tuple[str, ...]
    timeout_seconds: float = TIMEOUT_SECONDS
    client_factory: Callable[[float], httpx.AsyncClient] = _client

    async def _request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        timeout_seconds: float | None = None,
        accept: str = "application/json",
        body: Mapping[str, object] | None = None,
    ) -> httpx.Response:
        """Send one request and return the answer with a success status.

        Raises:
            PaperlessError: The host is not allowed, Paperless does not answer in time,
                or it answers with a redirect or an error.
        """
        if not address_allowed(self.base_url, self.allowlist):
            raise PaperlessError("blocked")
        limit = timeout_seconds or self.timeout_seconds
        try:
            async with self.client_factory(limit) as client:
                response = await client.request(
                    method,
                    f"{self.base_url}{path}",
                    params=params,
                    headers={"Authorization": f"Token {self.token}", "Accept": accept},
                    json=body,
                    timeout=limit,
                )
        except httpx.TimeoutException as exc:
            raise PaperlessError("timeout") from exc
        except httpx.HTTPError as exc:
            raise PaperlessError("unreachable") from exc
        if 300 <= response.status_code < 400:
            raise PaperlessError("redirect")
        if response.status_code in (401, 403):
            raise PaperlessError("unauthorized")
        if not 200 <= response.status_code < 300:
            raise PaperlessError("status")
        return response

    async def _send(
        self,
        method: Literal["GET"],
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        timeout_seconds: float | None = None,
    ) -> object:
        """Send one request and return the JSON of the answer.

        Raises:
            PaperlessError: The request fails or the answer is no JSON.
        """
        response = await self._request(
            method,
            path,
            params=params,
            timeout_seconds=timeout_seconds,
        )
        try:
            return response.json()
        except ValueError as exc:
            raise PaperlessError("format") from exc

    async def check(self, timeout_seconds: float | None = None) -> None:
        """Read one document row, which proves the address and the token.

        Raises:
            PaperlessError: The connection does not work.
        """
        body = await self._send(
            "GET", "/api/documents/", params={"page_size": "1"}, timeout_seconds=timeout_seconds
        )
        if not isinstance(body, dict) or "results" not in body:
            raise PaperlessError("format")

    async def _document(self, document_id: int) -> dict[str, Any]:
        body = await self._send("GET", f"/api/documents/{document_id}/")
        if not isinstance(body, dict):
            raise PaperlessError("format")
        return body

    async def _type_names(self, ids: Sequence[int], timeout_seconds: float) -> dict[int, str]:
        """Read the names of the document types with these ids."""
        if not ids:
            return {}
        body = await self._send(
            "GET",
            "/api/document_types/",
            params={"id__in": ",".join(str(i) for i in ids), "page_size": str(len(ids))},
            timeout_seconds=timeout_seconds,
        )
        rows = body.get("results") if isinstance(body, dict) else None
        return {
            type_id: name
            for row in (rows if isinstance(rows, list) else [])
            if isinstance(row, dict)
            and (type_id := _int(row.get("id"))) is not None
            and isinstance(name := row.get("name"), str)
        }

    async def search(
        self, query: str, timeout_seconds: float = SEARCH_TIMEOUT_SECONDS
    ) -> list[DocumentHit]:
        """Search the documents by title and content, the best hits first.

        An empty query answers the documents that Paperless added last. The answer
        has at most `SEARCH_LIMIT` hits.

        Raises:
            PaperlessError: A call fails or the answer is not the list of the API.
        """
        text = query.strip()
        params = {
            "page_size": str(SEARCH_LIMIT),
            "fields": "id,title,created,document_type",
            **({"query": text} if text else {"ordering": "-added"}),
        }
        body = await self._send(
            "GET", "/api/documents/", params=params, timeout_seconds=timeout_seconds
        )
        return await self._hits(body, timeout_seconds)

    async def _hits(self, body: object, timeout_seconds: float) -> list[DocumentHit]:
        """Read the rows of a document list, with the name of each document type."""
        rows = body.get("results") if isinstance(body, dict) else None
        if not isinstance(rows, list):
            raise PaperlessError("format")
        found = [
            (document_id, row)
            for row in rows[:SEARCH_LIMIT]
            if isinstance(row, dict) and (document_id := _int(row.get("id"))) is not None
        ]
        type_ids = sorted({t for _, row in found if (t := _int(row.get("document_type")))})
        names = await self._type_names(type_ids, timeout_seconds)
        return [
            DocumentHit(
                document_id=document_id,
                title=str(row.get("title") or document_id),
                document_type=names.get(_int(row.get("document_type")) or 0),
                created=_date(row.get("created")),
            )
            for document_id, row in found
        ]

    async def document(
        self, document_id: int, timeout_seconds: float = SEARCH_TIMEOUT_SECONDS
    ) -> DocumentHit | None:
        """Read the title, the type and the date of one document, or None without it.

        The read is a list with a filter by the number, so a document that Paperless
        does not have is an empty answer and not an error.

        Raises:
            PaperlessError: A call fails or the answer is not the list of the API.
        """
        body = await self._send(
            "GET",
            "/api/documents/",
            params={
                "id__in": str(document_id),
                "page_size": "1",
                "fields": "id,title,created,document_type",
            },
            timeout_seconds=timeout_seconds,
        )
        hits = await self._hits(body, timeout_seconds)
        return next((hit for hit in hits if hit.document_id == document_id), None)

    async def title(self, document_id: int) -> str:
        """Read the title of one document.

        Raises:
            PaperlessError: A call fails.
        """
        document = await self._document(document_id)
        return str(document.get("title") or document_id)

    async def tags(self, page: int = 1) -> list[Tag]:
        """Read each tag of the instance from ``page`` on, sorted by name (spec 003461).

        Raises:
            PaperlessError: A call fails or the answer is not the list of the API.
        """
        body = await self._send(
            "GET",
            "/api/tags/",
            params={"page": str(page), "page_size": str(IMPORT_PAGE_SIZE)},
        )
        rows = body.get("results") if isinstance(body, dict) else None
        if not isinstance(rows, list):
            raise PaperlessError("format")
        found = [
            Tag(tag_id, str(row.get("name") or tag_id))
            for row in rows
            if isinstance(row, dict) and (tag_id := _int(row.get("id"))) is not None
        ]
        more = isinstance(body, dict) and bool(body.get("next")) and page < IMPORT_MAX_PAGES
        rest = await self.tags(page + 1) if more else []
        return sorted([*found, *rest], key=lambda tag: tag.name.casefold())

    async def can_write(self) -> bool:
        """Tell whether the account may change documents and add notes (spec 003466).

        Paperless names the rights of the account in ``/api/ui_settings/``, as
        ``change_document`` or as ``documents.change_document``.

        Raises:
            PaperlessError: A call fails.
        """
        body = await self._send("GET", "/api/ui_settings/")
        rights = body.get("permissions") if isinstance(body, dict) else None
        names = {
            str(name).rsplit(".", 1)[-1] for name in (rights if isinstance(rights, list) else [])
        }
        return names >= WRITE_RIGHTS

    async def inbox(
        self,
        tag: int,
        skip_tags: Sequence[int],
        skip_ids: Collection[int],
        limit: int,
        page: int = 1,
    ) -> list[int]:
        """The numbers of the documents with ``tag`` and without ``skip_tags``, newest first.

        The answer leaves out each number in ``skip_ids`` and has at most ``limit`` numbers
        (spec 003462, 003463).

        Raises:
            PaperlessError: A call fails or the answer is not the list of the API.
        """
        body = await self._send(
            "GET",
            "/api/documents/",
            params={
                "tags__id__all": str(tag),
                "tags__id__none": ",".join(str(t) for t in skip_tags),
                "ordering": "-added",
                "fields": "id",
                "page": str(page),
                "page_size": str(IMPORT_PAGE_SIZE),
            },
        )
        rows = body.get("results") if isinstance(body, dict) else None
        if not isinstance(rows, list):
            raise PaperlessError("format")
        found = [
            number
            for row in rows
            if isinstance(row, dict)
            and (number := _int(row.get("id"))) is not None
            and number not in skip_ids
        ][:limit]
        more = (
            len(found) < limit
            and isinstance(body, dict)
            and bool(body.get("next"))
            and page < IMPORT_MAX_PAGES
        )
        rest = (
            await self.inbox(tag, skip_tags, skip_ids, limit - len(found), page + 1) if more else []
        )
        return [*found, *rest]

    async def original(self, document_id: int, max_bytes: int) -> bytes:
        """Read the original file of one document, as Paperless got it (spec 003463).

        Raises:
            PaperlessError: A call fails, or the file has more than ``max_bytes``
                (`too_large`).
        """
        response = await self._request(
            "GET",
            f"/api/documents/{document_id}/download/",
            params={"original": "true"},
            accept="*/*",
        )
        if len(response.content) > max_bytes:
            raise PaperlessError("too_large")
        return response.content

    async def add_tag(self, document_id: int, tag: int) -> None:
        """Add one tag to one document and change nothing else (spec 003464).

        Raises:
            PaperlessError: A call fails; `unauthorized` when the account may not.
        """
        await self._request(
            "POST",
            "/api/documents/bulk_edit/",
            body={"documents": [document_id], "method": "add_tag", "parameters": {"tag": tag}},
        )

    async def add_note(self, document_id: int, note: str) -> None:
        """Add one note to one document (spec 003464).

        Raises:
            PaperlessError: A call fails; `unauthorized` when the account may not.
        """
        await self._request("POST", f"/api/documents/{document_id}/notes/", body={"note": note})

    async def download(self, document_id: int, max_bytes: int) -> bytes:
        """Read the PDF version of one document, the archive version of Paperless.

        The request accepts ``*/*``: Paperless matches the Accept header of the download
        route against its JSON renderers before it sends the file, so ``application/pdf``
        gets 406. The size check and the PDF check of the caller still hold.

        Raises:
            PaperlessError: A call fails, or the file has more than ``max_bytes``
                (`too_large`).
        """
        response = await self._request(
            "GET", f"/api/documents/{document_id}/download/", accept="*/*"
        )
        if len(response.content) > max_bytes:
            raise PaperlessError("too_large")
        return response.content


def link_address(base_url: str | None, public_url: str | None) -> str | None:
    """The address that a browser link names: the address for links, else the address.

    The server calls the API only on ``base_url``. A person opens Paperless on its public
    name, which often differs (spec 002844). None without either.
    """
    return public_url or base_url or None


def link_address_valid(url: str) -> bool:
    """Tell whether an address for links is an absolute ``http`` or ``https`` address.

    The server never calls it, so the allowlist does not apply (spec 002844).
    """
    parts = urlsplit(url)
    return parts.scheme.lower() in ("http", "https") and bool(parts.hostname)


def document_url(address: str, document_id: int) -> str:
    """The address of a document in the web UI of Paperless.

    ``address`` is the result of `link_address`, never the API address alone.
    """
    return f"{address}/documents/{document_id}/details"
