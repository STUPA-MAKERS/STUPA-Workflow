"""HTTP client of the document service (rules 000033 and 000041 of STUPA-MAKERS/templates).

The platform calls three routes at ``DOCUMENT_SERVICE_URL`` (spec 003299):

* ``GET /documents``: the catalog of the document types, their editions and schemas
  (spec 003305);
* ``POST /documents``: a dataset in, the PDF out (spec 003306);
* ``POST /documents/read``: a PDF in, its facts out (spec 003307).

The service has no authentication; the operator lets only the platform reach it
(spec 003316). An error answer is ``application/problem+json``. A 422 of a dataset lists
its ``errors`` with a JSON pointer ``path`` each; :class:`DatasetRejected` carries them to
the form. Every other failure is :class:`DocumentServiceError`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.settings import Settings

_PDF = "application/pdf"
_MAX_DETAIL = 300


class DocumentServiceError(RuntimeError):
    """The document service did not answer, or answered with an error."""

    def __init__(self, detail: str, *, status: int | None = None) -> None:
        """Store the short reason and the HTTP status (None for a transport error)."""
        super().__init__(detail[:_MAX_DETAIL])
        self.status = status


@dataclass(frozen=True, slots=True)
class FieldError:
    """One error of a rejected dataset: the JSON pointer of the field and the message."""

    path: str
    message: str


class DatasetRejected(DocumentServiceError):
    """The service answered 422: the dataset does not match its schema."""

    def __init__(self, errors: tuple[FieldError, ...]) -> None:
        """Store the errors of the fields."""
        super().__init__("The dataset does not match its schema.", status=422)
        self.errors = errors


class _Wire(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)


class CatalogEdition(_Wire):
    """One edition of a document type with the schema of its ``data``."""

    version: str = Field(alias="edition")
    json_schema: dict[str, Any] = Field(alias="schema")
    recommended: dict[str, Any] | None = None


class CatalogType(_Wire):
    """One document type of the catalog (rule 000049 of STUPA-MAKERS/templates; spec 003305)."""

    type: str = Field(alias="number")
    title: str
    newest: str
    editions: tuple[CatalogEdition, ...]


class CatalogFallback(_Wire):
    """The fallback document: a document without a type (rule 000050 of STUPA-MAKERS/templates)."""

    json_schema: dict[str, Any] = Field(alias="schema")


class Catalog(_Wire):
    """The answer of ``GET /documents``."""

    types: tuple[CatalogType, ...]
    fallback: CatalogFallback | None = None

    def find(self, doc_type: str) -> CatalogType | None:
        """Return the type with the number ``doc_type``, else None."""
        return next((t for t in self.types if t.type == doc_type), None)

    def edition(self, doc_type: str, edition: str) -> CatalogEdition | None:
        """Return the edition of the type, else None."""
        found = self.find(doc_type)
        return next((e for e in found.editions if e.version == edition), None) if found else None

    def has(self, doc_type: str, edition: str) -> bool:
        """Tell if the catalog has the type with this edition."""
        found = self.find(doc_type)
        return found is not None and any(e.version == edition for e in found.editions)


class ReadAnswer(_Wire):
    """The answer of ``POST /documents/read`` (rule 000041 of STUPA-MAKERS/templates)."""

    source: Literal["attachment", "markers", "none"]
    type: str | None = None
    version: str | None = None
    uri: str | None = None
    title: str | None = None
    correspondent: str | None = None
    read_date: date | None = Field(default=None, alias="date")
    signature: Literal["valid", "invalid", "unknown_key", "absent"] = "absent"
    dataset: dict[str, Any] | None = None


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text or f"HTTP {response.status_code}"
    return str(body.get("title") or body) if isinstance(body, dict) else str(body)


def _field_errors(response: httpx.Response) -> tuple[FieldError, ...]:
    try:
        body = response.json()
    except ValueError:
        return ()
    raw = body.get("errors") if isinstance(body, dict) else None
    return tuple(
        FieldError(path=str(item.get("path", "")), message=str(item.get("message", "")))
        for item in (raw if isinstance(raw, list) else [])
        if isinstance(item, dict)
    )


@dataclass(frozen=True, slots=True)
class DocumentServiceClient:
    """Thin async client of the document service."""

    base_url: str
    timeout_seconds: float = 30.0

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"

    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:  # noqa: ANN401
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                return await client.request(method, self._url(path), **kwargs)
        except httpx.HTTPError as exc:
            raise DocumentServiceError(f"transport error ({type(exc).__name__})") from exc

    async def catalog(self) -> Catalog:
        """Read the catalog of the document types (spec 003305).

        Raises:
            DocumentServiceError: The service failed or answered no catalog.
        """
        response = await self._send("GET", "/documents")
        if response.status_code != httpx.codes.OK:
            raise DocumentServiceError(_detail(response), status=response.status_code)
        try:
            return Catalog.model_validate_json(response.content)
        except ValidationError as exc:
            raise DocumentServiceError("the catalog has a wrong form") from exc

    async def render(self, dataset: dict[str, Any]) -> bytes:
        """Send a dataset and return the bytes of the PDF (spec 003306).

        Raises:
            DatasetRejected: The service answered 422 with the errors of the fields.
            DocumentServiceError: Any other failure.
        """
        response = await self._send("POST", "/documents", json=dataset)
        if response.status_code == httpx.codes.UNPROCESSABLE_ENTITY:
            raise DatasetRejected(_field_errors(response))
        if response.status_code != httpx.codes.OK or not response.headers.get(
            "content-type", ""
        ).startswith(_PDF):
            raise DocumentServiceError(_detail(response), status=response.status_code)
        return response.content

    async def read(self, pdf: bytes) -> ReadAnswer:
        """Send a PDF and return its facts (spec 003307).

        Raises:
            DocumentServiceError: The service failed, refused the PDF or answered no facts.
        """
        response = await self._send(
            "POST", "/documents/read", content=pdf, headers={"Content-Type": _PDF}
        )
        if response.status_code != httpx.codes.OK:
            raise DocumentServiceError(_detail(response), status=response.status_code)
        try:
            return ReadAnswer.model_validate_json(response.content)
        except ValidationError as exc:
            raise DocumentServiceError("the read answer has a wrong form") from exc


def build_document_client(settings: Settings) -> DocumentServiceClient | None:
    """Return the client of the configured service, else None (spec 003299)."""
    if not settings.documents_configured or not settings.document_service_url:
        return None
    return DocumentServiceClient(
        base_url=settings.document_service_url,
        timeout_seconds=settings.document_service_timeout_seconds,
    )
