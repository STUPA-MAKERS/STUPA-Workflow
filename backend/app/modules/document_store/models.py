"""Tables of the documents: ``document`` and ``document_version`` (spec 003302).

A document is one row with its number, its document type, the edition, the title, the
correspondent and its source element ``from`` (spec 003303). Each PDF of a document is a
row of ``document_version`` (spec 003309): the generated PDF, each uploaded PDF, each new
render. ``current`` names the number of the version that the document shows.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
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
ORIGINS: tuple[str, ...] = ("generated", "uploaded")
#: Where the read of an upload found the facts (rule 000041 of STUPA-MAKERS/templates).
READ_SOURCES: tuple[str, ...] = ("attachment", "markers", "none")
#: The states of a signature (rule 000041 of STUPA-MAKERS/templates).
SIGNATURE_STATES: tuple[str, ...] = ("valid", "invalid", "unknown_key", "absent")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def format_document_number(number: str) -> str:
    """Render the number of a document with its ``D-`` (spec 003302)."""
    return f"D-{number}"


class Document(UUIDPkMixin, TimestampMixin, Base):
    """One document (spec 003302).

    Attributes:
        number: The eight random characters of the number.
        doc_type: The number of the document type, for example ``VS-FIN-KAS-01``; NULL for
            an upload whose type the read did not find.
        edition: The edition of the document type, for example ``2026-12.1``, else NULL.
        title: The title; the title of the type unless a person changed it, else NULL.
        correspondent: The person or the body under which a program files it, else NULL.
        from_kind: The kind of the source element (spec 003303), else NULL.
        from_id: The id of the source element, else NULL.
        variant: A name that tells two documents of one source apart, else NULL.
        current: The number of the version that the document shows.
        created_by: The account that made the document, else NULL.
    """

    __tablename__ = "document"

    number: Mapped[str] = mapped_column(Text, default=draw_number, unique=True)
    doc_type: Mapped[str | None] = mapped_column("type", Text, nullable=True)
    edition: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    correspondent: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    variant: Mapped[str | None] = mapped_column(Text, nullable=True)
    current: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("(from_kind IS NULL) = (from_id IS NULL)", name="from_pair"),
        CheckConstraint("current >= 1", name="current"),
        Index("ix_document_from", "from_kind", "from_id"),
    )


class DocumentVersion(UUIDPkMixin, CreatedAtMixin, Base):
    """One PDF of a document (spec 003309).

    Attributes:
        document_id: The document.
        number: The count of the version in its document, from 1.
        origin: ``generated`` or ``uploaded``.
        storage_key: The key of the PDF in the object storage.
        size: The bytes of the PDF.
        dataset: The dataset that the platform sent, or that the read found, else NULL.
        read_source: Where the read of an upload found the facts, else NULL.
        signature: The state of the signature of the dataset.
        read_date: The date that the read found, else NULL.
        created_by: The account that made or uploaded the version, else NULL.
        created_at: The time of the version.
    """

    __tablename__ = "document_version"

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(Text)
    storage_key: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    dataset: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    read_source: Mapped[str | None] = mapped_column(Text, nullable=True)
    signature: Mapped[str] = mapped_column(Text)
    read_date: Mapped[date | None] = mapped_column(Date, nullable=True)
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
        CheckConstraint("number >= 1", name="number"),
        Index("ix_document_version_document_id", "document_id"),
    )


#: The kinds of source element that a mapping reads (spec 003312), the Antrag first.
MAPPING_SOURCES: tuple[str, ...] = ("application",)


class DocumentMapping(UUIDPkMixin, TimestampMixin, Base):
    """The fields of a document type, read from the data of the platform (spec 003310).

    A row without ``application_type_id`` maps a type and edition for one kind of source
    (spec 003310). A row with it is the mapping of the form of that Antragsart (spec
    003311); each Antragsart has at most one.

    Attributes:
        doc_type: The number of the document type.
        edition: The edition of the document type.
        source_kind: The kind of the source element.
        application_type_id: The Antragsart of a form mapping, else NULL.
        fields: The JsonLogic expression of each field, by its dot path (spec 003312).
        updated_by: The account of the last change, else NULL.
    """

    __tablename__ = "document_mapping"

    doc_type: Mapped[str] = mapped_column("type", Text)
    edition: Mapped[str] = mapped_column(Text)
    source_kind: Mapped[str] = mapped_column(Text, default="application")
    application_type_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application_type.id", ondelete="CASCADE"), nullable=True
    )
    fields: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint(f"source_kind IN ({_in(MAPPING_SOURCES)})", name="source_kind"),
        Index(
            "uq_document_mapping_type",
            "type",
            "edition",
            "source_kind",
            unique=True,
            postgresql_where=text("application_type_id IS NULL"),
        ),
        Index(
            "uq_document_mapping_form",
            "application_type_id",
            unique=True,
            postgresql_where=text("application_type_id IS NOT NULL"),
        ),
    )
