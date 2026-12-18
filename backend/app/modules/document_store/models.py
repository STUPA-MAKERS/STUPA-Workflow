"""Tables of the documents: ``document_type``, ``document`` and ``document_version``.

A document type is one configured kind of paper with a fixed Type UUID (spec 003368): a
document form, an Antragsart, the protocol or the Haushaltsplan. Its saved states are
config revisions (spec 003369, 003371); the row holds the newest one. A document is one
row with its number, its format, the ID, the edition, the title, the correspondent and
its element ``from`` (spec 003302, 003303). Each PDF of a document is a row of
``document_version`` (spec 003309). ``current`` names the number of the version that the
document shows.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin, TimestampMixin, UUIDPkMixin
from app.shared.numbers import draw_number

#: How a version came to the platform.
ORIGINS: tuple[str, ...] = ("generated", "uploaded", "paperless")
#: Where the read of an upload found the facts (rule 000041 of STUPA-MAKERS/templates).
READ_SOURCES: tuple[str, ...] = ("attachment", "markers", "none")
#: The states of a signature: the read states (rule 000041 of STUPA-MAKERS/templates) and
#: ``signed`` for a version that the platform made (spec 003309).
SIGNATURE_STATES: tuple[str, ...] = ("signed", "valid", "invalid", "unknown_key", "absent")
#: The states of the examination of a scan (spec 003384).
SCAN_STATES: tuple[str, ...] = ("pending", "done", "failed", "unreadable")
#: The formats of a dataset (rule 000029 of STUPA-MAKERS/templates).
FORMATS: tuple[str, ...] = ("form", "minutes")
#: The kinds of a document type (spec 003368).
TYPE_KINDS: tuple[str, ...] = (
    "form",
    "application",
    "protocol",
    "plan",
    "staff_request",
    "staff_month",
)
#: The kinds with one type for the whole platform (spec 003368, 003623).
SINGLE_KINDS: tuple[str, ...] = ("protocol", "plan", "staff_request", "staff_month")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def format_document_number(number: str) -> str:
    """Render the number of a document with its ``D-`` (spec 003302)."""
    return f"D-{number}"


def type_label(title: str | None, key: str | None) -> str | None:
    """The ID of a document type with its title, as ``<title> (<ID>)`` (spec 003420)."""
    if key is None:
        return None
    return f"{title} ({key})" if title else key


class DocumentType(UUIDPkMixin, TimestampMixin, Base):
    """One document type (spec 003368); ``id`` is the Type UUID.

    Attributes:
        kind: ``form``, ``application``, ``protocol``, ``plan``, ``staff_request`` or
            ``staff_month`` (spec 003623).
        application_type_id: The Antragsart of a type of the kind ``application``.
        key: The ID (spec 003339, 003311), else NULL.
        edition: The edition (spec 003370), else NULL.
        title: The title, else NULL.
        content: The sections and the signature fields of a form or of the protocol.
        active: Whether the tab offers the form (spec 003338).
        revision_id: The config revision of the newest revision (spec 003371).
        deleted_at: The time of the delete (spec 003372), else NULL.
    """

    __tablename__ = "document_type"

    kind: Mapped[str] = mapped_column(Text)
    application_type_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application_type.id", ondelete="SET NULL"), nullable=True
    )
    key: Mapped[str | None] = mapped_column(Text, nullable=True)
    edition: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    revision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("config_revision.id", ondelete="RESTRICT"), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(f"kind IN ({_in(TYPE_KINDS)})", name="kind"),
        CheckConstraint(
            "(kind = 'application') = (application_type_id IS NOT NULL OR deleted_at IS NOT NULL)",
            name="application_pair",
        ),
        CheckConstraint("kind <> 'form' OR key IS NOT NULL", name="form_key"),
        Index(
            "uq_document_type_form_key",
            "key",
            unique=True,
            postgresql_where=text("kind = 'form' AND deleted_at IS NULL"),
        ),
        Index(
            "uq_document_type_application",
            "application_type_id",
            unique=True,
            postgresql_where=text("application_type_id IS NOT NULL"),
        ),
        Index(
            "uq_document_type_single",
            "kind",
            unique=True,
            postgresql_where=text(f"kind IN ({_in(SINGLE_KINDS)})"),
        ),
    )


class Document(UUIDPkMixin, TimestampMixin, Base):
    """One document (spec 003302).

    Attributes:
        number: The eight random characters of the number.
        format: ``form`` or ``minutes``.
        type_id: The document type (spec 003368), else NULL for a document from before.
        doc_type: The ID of the revision of the current version (spec 003373), else NULL.
        edition: The edition of that revision, else NULL.
        title: The title (spec 003324), else NULL.
        correspondent: The name of the Team of the element (spec 003325), else NULL.
        from_kind: The kind of the source element (spec 003303), else NULL.
        from_id: The id of the source element, else NULL.
        variant: A name that tells two documents of one source apart, else NULL.
        current: The number of the version that the document shows.
        rerender: Whether the worker must render the document again (spec 003361).
        created_by: The account that made the document, else NULL.
    """

    __tablename__ = "document"

    number: Mapped[str] = mapped_column(Text, default=draw_number, unique=True)
    format: Mapped[str] = mapped_column(Text, default="form", server_default="form")
    type_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_type.id", ondelete="RESTRICT"), nullable=True
    )
    doc_type: Mapped[str | None] = mapped_column("type", Text, nullable=True)
    edition: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    correspondent: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    current: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    rerender: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("(from_kind IS NULL) = (from_id IS NULL)", name="from_pair"),
        CheckConstraint("current >= 1", name="current"),
        CheckConstraint(f"format IN ({_in(FORMATS)})", name="format"),
        Index("ix_document_from", "from_kind", "from_id"),
        Index(
            "uq_document_from_variant",
            "from_kind",
            "from_id",
            text("coalesce(variant, '')"),
            unique=True,
            postgresql_where=text("from_kind IS NOT NULL"),
        ),
    )


class DocumentVersion(UUIDPkMixin, CreatedAtMixin, Base):
    """One PDF of a document (spec 003309).

    Attributes:
        document_id: The document.
        number: The count of the version in its document, from 1.
        origin: ``generated``, ``uploaded`` or ``paperless`` (the scan import, spec 003470).
        storage_key: The key of the PDF in the object storage.
        size: The bytes of the PDF.
        revision_id: The revision of the document type that the PDF shows (spec 003373).
        content_hash: The hash of the content of a generated version (spec 003333).
        dataset: ``data`` of a version of a document form (spec 003334), else NULL.
        elements: The kind and the id of each chosen element of a version of a document
            form, by the dotted path of its value in ``data`` (spec 003427), else NULL.
        fields: The form fields that the read of an upload found (spec 003332), else NULL.
        read_source: Where the read of an upload found the facts, else NULL.
        signature: The state of the signature of the dataset.
        read_date: The date that the read found, else NULL.
        printed_version: ``v`` of the printed copy of an upload (spec 003307), else NULL.
        pages: For each page of a scan its page number and its alignment (spec 003383),
            else NULL.
        scan_state: The state of the examination of a scan (spec 003384), else NULL.
        scan_tries: The failed tries of the examination of a scan (spec 003384).
        scan_fields: The fields of the examined scan without their images (spec 003388),
            else NULL.
        file_sha256: The SHA-256 of the file as the upload or the import gave it, else NULL
            (spec 003468).
        paperless_id: The number of the Paperless document of an imported version, else
            NULL (spec 003469).
        signer_key: The Ed25519 public key in Base64 that signed the dataset, else NULL
            (spec 003474).
        signer_name: The name of that key, else NULL (spec 003474).
        created_by: The account that made or uploaded the version, else NULL.
        created_at: The time of the version.
    """

    __tablename__ = "document_version"

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(Text)
    storage_key: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    revision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("config_revision.id", ondelete="RESTRICT"), nullable=True
    )
    content_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    elements: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    fields: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    read_source: Mapped[str | None] = mapped_column(Text, nullable=True)
    signature: Mapped[str] = mapped_column(Text)
    read_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    printed_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pages: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    scan_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    scan_tries: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    scan_fields: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    file_sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    paperless_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signer_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    signer_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("document_id", "number", name="uq_document_version_number"),
        CheckConstraint(f"origin IN ({_in(ORIGINS)})", name="origin"),
        CheckConstraint(
            f"read_source IS NULL OR read_source IN ({_in(READ_SOURCES)})", name="read_source"
        ),
        CheckConstraint(f"signature IN ({_in(SIGNATURE_STATES)})", name="signature"),
        CheckConstraint(
            f"scan_state IS NULL OR scan_state IN ({_in(SCAN_STATES)})", name="scan_state"
        ),
        CheckConstraint("number >= 1", name="number"),
        Index("ix_document_version_document_id", "document_id"),
        Index(
            "ix_document_version_file_sha256",
            "file_sha256",
            postgresql_where=text("file_sha256 IS NOT NULL"),
        ),
        Index(
            "ix_document_version_scan_pending",
            "created_at",
            postgresql_where=text("scan_state = 'pending'"),
        ),
    )
