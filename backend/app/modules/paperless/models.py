"""ORM models of the Paperless integration: the connection and the linked documents."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Integer, Text, func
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
    """

    __tablename__ = "paperless_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    public_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    token: Mapped[str | None] = mapped_column(Sealed("paperless_settings.token"), nullable=True)
    insert_enabled: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)

    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)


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
