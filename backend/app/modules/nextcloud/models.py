"""ORM models of the Nextcloud integration: the linked accounts and the linked files."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UUIDPkMixin
from app.shared.sealed import Sealed


class NextcloudAccount(UUIDPkMixin, Base):
    """The Nextcloud account of a person in one cloud (spec 003254, 003255).

    Attributes:
        principal_id: The person of the platform.
        cloud_key: The key of the cloud in `NEXTCLOUD_CLOUDS`. A row of a cloud that left
            the list stays, but no read uses it.
        user_id: The user id of the person in Nextcloud.
        display_name: The name of the person in Nextcloud, for the account page.
        access_token: The access token, sealed. NULL after a refused refresh: the page
            then shows `Neu verbinden`.
        refresh_token: The refresh token, sealed, NULL with the access token.
        expires_at: The end of the access token.
        linked_at: The moment of the link.
    """

    __tablename__ = "nextcloud_account"

    principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("principal.id", ondelete="CASCADE"), index=True
    )
    cloud_key: Mapped[str] = mapped_column(Text)
    user_id: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text, server_default="")
    access_token: Mapped[str | None] = mapped_column(
        Sealed("nextcloud_account.access_token"), nullable=True
    )
    refresh_token: Mapped[str | None] = mapped_column(
        Sealed("nextcloud_account.refresh_token"), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("principal_id", "cloud_key", name="uq_nextcloud_account_cloud"),
    )


class NextcloudFile(Base):
    """A linked Nextcloud file: the key of its cloud and its `fileId` (spec 003256).

    The id comes from the key and the `fileId` (``files.file_ref``), so the link search
    names a file before its row exists. The row holds no name, path or content
    (spec 000177).
    """

    __tablename__ = "nextcloud_file"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    cloud_key: Mapped[str] = mapped_column(Text)
    file_id: Mapped[int] = mapped_column(BigInteger)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("cloud_key", "file_id", name="uq_nextcloud_file_ref"),)
