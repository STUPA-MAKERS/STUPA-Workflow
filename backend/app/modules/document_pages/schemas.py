"""Wire models of the documents and of the document types (spec 003302, 003309, 003338)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from app.modules.document_store.forms import FormContent
from app.modules.todos.schemas import TodoLinkKind
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

Signature = Literal["signed", "valid", "invalid", "unknown_key", "absent"]
#: The filter of the tab Dokumente (spec 003313).
Segment = Literal["all", "forms", "elements"]
type Key = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[^\n\r]+$")]
type Edition = Annotated[str, StringConstraints(min_length=1, max_length=20, pattern=r"^[^\n\r]+$")]
type Title = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[^\n\r]+$")]


class SourceRef(FrozenStrictCamelModel, frozen=True):
    """The element of a document (spec 003303)."""

    kind: TodoLinkKind
    id: UUID


class DocumentOut(FrozenCamelModel, frozen=True):
    """One document as its reader sees it (spec 003302, 003345)."""

    id: UUID
    number: str
    format: Literal["form", "minutes"]
    doc_type: str | None = Field(alias="type")
    type_title: str | None = Field(alias="typeTitle")
    edition: str | None
    title: str | None
    correspondent: str | None
    source: SourceRef | None = Field(alias="from")
    source_title: str | None = Field(alias="fromTitle")
    variant: str | None
    current: int
    origin: Literal["generated", "uploaded", "paperless"]
    signature: Signature
    signer_key: str | None = Field(default=None, alias="signerKey")
    signer_own: bool = Field(default=False, alias="signerOwn")
    doc_date: date = Field(alias="date")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    can_manage: bool = Field(alias="canManage")
    can_delete: bool = Field(alias="canDelete")


class DocumentsOut(FrozenCamelModel, frozen=True):
    """A page of documents."""

    items: tuple[DocumentOut, ...]
    total: int


class FieldOut(FrozenCamelModel, frozen=True):
    """One text or choice field of an upload that has a value (spec 003332)."""

    label: str
    kind: Literal["text", "choice"]
    value: str | list[str]


class ScanFieldOut(FrozenCamelModel, frozen=True):
    """One field of a scan that shows handwriting (spec 003388).

    ``index`` names the image at ``/documents/{id}/versions/{n}/fields/{index}/image``.
    """

    index: int
    label: str
    kind: Literal["text", "choice", "signature"]
    page: int
    value: str | list[str] | None
    image: bool


class PageOut(FrozenCamelModel, frozen=True):
    """One page of a scan: its page number in the document and its alignment (spec 003383)."""

    page: int | None
    aligned: bool


class VersionOut(FrozenCamelModel, frozen=True):
    """One version of a document (spec 003309, 003345).

    ``paperlessId`` and ``paperlessUrl`` name the Paperless document of an imported scan
    (spec 003469).
    """

    number: int
    origin: Literal["generated", "uploaded", "paperless"]
    size: int
    signature: Signature
    signer_key: str | None = Field(default=None, alias="signerKey")
    signer_own: bool = Field(default=False, alias="signerOwn")
    edition: str | None
    read_source: Literal["attachment", "markers", "none"] | None = Field(alias="readSource")
    read_date: date | None = Field(alias="readDate")
    fields: tuple[FieldOut, ...]
    printed_version: int | None = Field(alias="printedVersion")
    pages: tuple[PageOut, ...]
    scan_state: Literal["pending", "done", "failed", "unreadable"] | None = Field(alias="scanState")
    scan_fields: tuple[ScanFieldOut, ...] = Field(alias="scanFields")
    created_by: str | None = Field(alias="createdBy")
    created_at: datetime = Field(alias="createdAt")
    current: bool
    paperless_id: int | None = Field(default=None, alias="paperlessId")
    paperless_url: str | None = Field(default=None, alias="paperlessUrl")


class UploadOut(FrozenCamelModel, frozen=True):
    """The document that an upload added a version to or made (spec 003307, 003366)."""

    document: DocumentOut
    created: bool


class SignerOut(FrozenCamelModel, frozen=True):
    """The key that signed the dataset of a checked file (spec 003476).

    ``key`` is NULL with the state ``unknown_key``; ``own`` tells the key of the platform.
    """

    name: str
    key: str | None
    own: bool


class CheckHitOut(FrozenCamelModel, frozen=True):
    """A document that the check found (spec 003476).

    ``id``, ``number`` and ``title`` are NULL when the caller may not read the document.
    ``version`` is the number of the version with the same file, else NULL.
    """

    id: UUID | None
    number: str | None
    title: str | None
    version: int | None = None


class CheckTypeOut(FrozenCamelModel, frozen=True):
    """The type and the revision that ``t`` and ``r`` of a checked file name (spec 003476)."""

    key: str | None
    title: str | None
    edition: str | None


class CheckOut(FrozenCamelModel, frozen=True):
    """What the platform knows about a file; nothing is stored (spec 003476)."""

    signature: Literal["valid", "invalid", "unknown_key", "absent"]
    signer: SignerOut | None
    same_file: CheckHitOut | None = Field(alias="sameFile")
    document: CheckHitOut | None
    doc_type: CheckTypeOut | None = Field(alias="type")
    possible: bool
    refusal: str | None


class DocumentsDownload(FrozenStrictCamelModel, frozen=True):
    """The documents of one ZIP file (spec 003402)."""

    ids: tuple[UUID, ...] = Field(min_length=1, max_length=50)


class DocumentCreate(FrozenStrictCamelModel, frozen=True):
    """A document from a document form and the typed values (spec 003343, 003344)."""

    form_id: UUID = Field(alias="formId")
    values: dict[str, Any] = Field(default_factory=dict)


class PrintForHand(FrozenStrictCamelModel, frozen=True):
    """The typed values of a print for filling by hand (spec 003365). Nothing is stored."""

    values: dict[str, Any] = Field(default_factory=dict)


class DocumentUpdate(FrozenStrictCamelModel, frozen=True):
    """A change of the title of a document (spec 003324). No other field can change."""

    title: Annotated[str, StringConstraints(min_length=1, max_length=300)]


class PublicKeyOut(FrozenCamelModel, frozen=True):
    """The public key of the documents (spec 003301)."""

    name: str
    algorithm: Literal["Ed25519"]
    key: str


class FormOut(FrozenCamelModel, frozen=True):
    """One document form (spec 003338, 003339, 003340, 003341)."""

    id: UUID
    key: str
    edition: str
    title: str
    content: FormContent
    active: bool
    revision: int
    updated_at: datetime = Field(alias="updatedAt")


class FormIn(FrozenStrictCamelModel, frozen=True):
    """The values of a document form (spec 003339, 003340, 003341)."""

    key: Key
    edition: Edition
    title: Title
    content: FormContent = FormContent()


class FormActive(FrozenStrictCamelModel, frozen=True):
    """The switch of a document form (spec 003338)."""

    active: bool


class ProtocolRow(FrozenStrictCamelModel, frozen=True):
    """A row of the first page of a protocol: a label and a fact (spec 003349)."""

    label: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    fact: Literal[
        "team",
        "date",
        "time",
        "duration",
        "kind",
        "form",
        "place",
        "keepers",
        "quorum",
        "present",
        "excused",
        "absent",
        "guests",
    ]


class ProtocolSection(FrozenStrictCamelModel, frozen=True):
    """A section of the first page of a protocol (spec 003349)."""

    title: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    rows: tuple[ProtocolRow, ...] = Field(default=(), max_length=40)


class ProtocolSignature(FrozenStrictCamelModel, frozen=True):
    """A signature field of a protocol (spec 003350)."""

    role: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    statement: Annotated[str, StringConstraints(min_length=1, max_length=300)] | None = None
    signer: Literal["keepers", "chair", "none"] = "none"


class ProtocolContent(FrozenStrictCamelModel, frozen=True):
    """The first page and the signature fields of the protocol (spec 003349, 003350)."""

    sections: tuple[ProtocolSection, ...] = Field(default=(), max_length=20)
    signatures: tuple[ProtocolSignature, ...] = Field(default=(), max_length=6)


class AssignmentIn(FrozenStrictCamelModel, frozen=True):
    """An assignment: ID, edition and title; all absent removes it (spec 003311)."""

    key: Key | None = None
    edition: Edition | None = None
    title: Title | None = None
    protocol: ProtocolContent | None = None


class AssignmentOut(FrozenCamelModel, frozen=True):
    """The assignment of an Antragsart, of the protocol or of the plan."""

    type_id: UUID = Field(alias="typeId")
    kind: Literal["application", "protocol", "plan", "staff_request", "staff_month"]
    application_type_id: UUID | None = Field(alias="applicationTypeId")
    name: str | None
    key: str | None
    edition: str | None
    title: str | None
    protocol: ProtocolContent | None
    revision: int
