"""The ORM model of a linked web address (spec 003390)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class LinkedUrl(Base):
    """A web address that a link names, stored once (spec 003390).

    The id comes from the normal form of the address (``links.url_ref``), so the same
    address gives the same row. A trigger on ``link`` deletes a row with its last link.

    Attributes:
        url: The normal form of the address (spec 003391).
        host: The host of the address, in lower case and punycode.
        title: The title that a person typed, shared by every element that links it.
        stored_at: The moment of the first link.
    """

    __tablename__ = "linked_url"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
    host: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
