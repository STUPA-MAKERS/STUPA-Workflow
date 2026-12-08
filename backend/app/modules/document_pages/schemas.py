"""Wire models of the documents (spec 003302, 003309, 003313)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.modules.todos.schemas import TodoLinkKind
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

Signature = Literal["valid", "invalid", "unknown_key", "absent"]
Segment = Literal["all", "unassigned"]


class SourceRef(FrozenStrictCamelModel, frozen=True):
    """The source element of a document (spec 003303)."""

    kind: TodoLinkKind
    id: UUID


class DocumentOut(FrozenCamelModel, frozen=True):
    """One document as its reader sees it (spec 003302)."""

    id: UUID
    number: str
    doc_type: str | None = Field(alias="type")
    edition: str | None
    title: str | None
    correspondent: str | None
    source: SourceRef | None = Field(alias="from")
    variant: str | None
    current: int
    origin: Literal["generated", "uploaded"]
    signature: Signature
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    can_manage: bool = Field(alias="canManage")


class DocumentsOut(FrozenCamelModel, frozen=True):
    """A page of documents."""

    items: tuple[DocumentOut, ...]
    total: int


class VersionOut(FrozenCamelModel, frozen=True):
    """One version of a document (spec 003309)."""

    number: int
    origin: Literal["generated", "uploaded"]
    size: int
    signature: Signature
    read_source: Literal["attachment", "markers", "none"] | None = Field(alias="readSource")
    read_date: date | None = Field(alias="readDate")
    created_at: datetime = Field(alias="createdAt")
    current: bool


class UploadOut(FrozenCamelModel, frozen=True):
    """The document that an upload replaced or made (spec 003307, 003308)."""

    document: DocumentOut
    created: bool


class CatalogEditionOut(FrozenCamelModel, frozen=True):
    """One edition of a document type with the schema of its ``data``."""

    version: str
    json_schema: dict[str, Any] = Field(alias="schema")
    form: dict[str, Any] | None = None


class CatalogTypeOut(FrozenCamelModel, frozen=True):
    """One document type of the catalog (spec 003305)."""

    doc_type: str = Field(alias="type")
    title: str
    newest: str
    editions: tuple[CatalogEditionOut, ...]


class CatalogOut(FrozenCamelModel, frozen=True):
    """The catalog of the document types and the schema of the fallback document."""

    types: tuple[CatalogTypeOut, ...]
    fallback_schema: dict[str, Any] | None = Field(alias="fallbackSchema")


class DocumentCreate(FrozenStrictCamelModel, frozen=True):
    """The values of a document to make (spec 003306, 003313)."""

    doc_type: str = Field(alias="type", min_length=1, max_length=40)
    edition: str = Field(min_length=1, max_length=20)
    data: dict[str, Any] | None = None
    values: dict[str, Any] | None = None
    title: str | None = Field(default=None, max_length=300)
    correspondent: str | None = Field(default=None, max_length=100)
    source: SourceRef | None = Field(default=None, alias="from")


class DocumentUpdate(FrozenStrictCamelModel, frozen=True):
    """A change of the title or the source of a document (spec 003308)."""

    title: str | None = Field(default=None, max_length=300)
    source: SourceRef | None = Field(default=None, alias="from")


class PublicKeyOut(FrozenCamelModel, frozen=True):
    """The public key of the documents (spec 003301)."""

    name: str
    algorithm: Literal["Ed25519"]
    key: str


MappingSource = Literal["application"]


class MappingOut(FrozenCamelModel, frozen=True):
    """One mapping of a document type or of a form (spec 003310, 003311)."""

    id: UUID
    doc_type: str = Field(alias="type")
    edition: str
    source_kind: MappingSource = Field(alias="sourceKind")
    application_type_id: UUID | None = Field(alias="applicationTypeId")
    fields: dict[str, Any]
    updated_at: datetime = Field(alias="updatedAt")


class TypeMappingIn(FrozenStrictCamelModel, frozen=True):
    """The mapping of a document type and edition for one kind of source (spec 003310)."""

    doc_type: str = Field(alias="type", min_length=1, max_length=40)
    edition: str = Field(min_length=1, max_length=20)
    source_kind: MappingSource = Field(default="application", alias="sourceKind")
    fields: dict[str, Any]


class FormMappingIn(FrozenStrictCamelModel, frozen=True):
    """The document type of the form of an Antragsart and its mapping (spec 003311)."""

    doc_type: str = Field(alias="type", min_length=1, max_length=40)
    edition: str = Field(min_length=1, max_length=20)
    fields: dict[str, Any]


class PrefillOut(FrozenCamelModel, frozen=True):
    """The values of the slots and the ``data`` that the mapping reads (spec 003312, 003313)."""

    doc_type: str = Field(alias="type")
    edition: str
    values: dict[str, Any]
    data: dict[str, Any]


class ApplicationDocumentCreate(FrozenStrictCamelModel, frozen=True):
    """Make the document of an Antrag from its form mapping (spec 003311)."""

    title: str | None = Field(default=None, max_length=300)
