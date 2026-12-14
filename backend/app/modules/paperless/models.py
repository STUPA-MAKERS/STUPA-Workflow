"""ORM models of the Paperless integration: the connection and the linked documents."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPkMixin
from app.shared.sealed import Sealed


class PaperlessSettings(Base):
    """The connection to one Paperless-ngx instance and its switch (single row id=1).

    Attributes:
        base_url: The address of the instance, or NULL without a connection. The server
            calls the API only on this address.
        public_url: The address for links, or NULL. Each browser link to Paperless names
            it, or ``base_url`` when it is NULL. The server never calls it
            (spec 002844).
        token: The token of the account of the platform. No read of the API returns it
            (spec 002515).
        insert_enabled: The switch `Aus Paperless einfügen`. It starts off
            (spec 002512). The links have no switch of their own (spec 002762).
        import_enabled: The switch `Scans übernehmen`. It starts off (spec 003460).
        import_tag_inbox: The id of the tag `Tag zu übernehmen` in Paperless (spec 003461).
        import_tag_done: The id of the tag `Tag übernommen`.
        import_tag_refused: The id of the tag `Tag abgelehnt`.
        import_interval: `Abstand (Minuten)` of the runs, 1 to 1440 (spec 003462).
        import_batch: `Dokumente je Lauf`, 1 to 500.
        import_actor: The account that last saved the import on; its links name it.
        import_started_at: The start of the last run (spec 003473).
        import_accepted: The accepted scans of the last run.
        import_refused: The refused scans of the last run.
        import_error: The code of the error of the last run, else NULL.
    """

    __tablename__ = "paperless_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    public_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    token: Mapped[str | None] = mapped_column(Sealed("paperless_settings.token"), nullable=True)
    insert_enabled: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    import_enabled: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    import_tag_inbox: Mapped[int | None] = mapped_column(Integer, nullable=True)
    import_tag_done: Mapped[int | None] = mapped_column(Integer, nullable=True)
    import_tag_refused: Mapped[int | None] = mapped_column(Integer, nullable=True)
    import_interval: Mapped[int] = mapped_column(Integer, server_default="5", default=5)
    import_batch: Mapped[int] = mapped_column(Integer, server_default="20", default=20)
    import_actor: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )
    import_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    import_accepted: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    import_refused: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    import_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint("import_interval BETWEEN 1 AND 1440", name="import_interval"),
        CheckConstraint("import_batch BETWEEN 1 AND 500", name="import_batch"),
    )


class PaperlessDocument(UUIDPkMixin, Base):
    """A Paperless document that a link names (spec 002763).

    The row is the end of each link to the document, so the platform stores a document
    once. The id comes from the number of the document (`links.document_ref`). The row
    keeps the title, the type and the date from the moment of the newest link, and no
    page calls Paperless to show them (spec 002765).

    Attributes:
        document_id: The number of the document in Paperless.
        title: The title of the document.
        document_type: The name of its document type, or NULL without one.
        created: The date of the document.
        stored_at: The moment of the newest link, which read these values.
    """

    __tablename__ = "paperless_document"

    document_id: Mapped[int] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(Text, server_default="")
    document_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    created: Mapped[date | None] = mapped_column(Date, nullable=True)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


#: The results of a Paperless document that the import read (spec 003467).
IMPORT_RESULTS: tuple[str, ...] = ("accepted", "refused", "pending")


class PaperlessImport(Base):
    """A Paperless document that the scan import read (spec 003467).

    Attributes:
        paperless_id: The number of the document in Paperless.
        result: ``accepted``, ``refused`` or ``pending`` (an outage, spec 003465).
        attempts: The failed attempts after an outage.
        code: The note of a refusal, for example ``document_not_recognized: no_revision``.
        document_id: The document of the platform that the scan became or matched.
        marked: Whether Paperless has the mark of the result (spec 003464). A run adds a
            missing mark again before it takes new documents.
        processed_at: The time of the last attempt.
    """

    __tablename__ = "paperless_import"

    paperless_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    result: Mapped[str] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    code: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document.id", ondelete="SET NULL"), nullable=True
    )
    marked: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "result IN (" + ", ".join(f"'{r}'" for r in IMPORT_RESULTS) + ")", name="result"
        ),
        Index(
            "ix_paperless_import_unmarked",
            "paperless_id",
            postgresql_where=text("NOT marked AND result <> 'pending'"),
        ),
        Index(
            "ix_paperless_import_refused",
            "processed_at",
            postgresql_where=text("result = 'refused'"),
        ),
    )
