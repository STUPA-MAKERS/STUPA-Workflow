"""API models of the Paperless integration."""

from __future__ import annotations

from datetime import date, datetime
from typing import Self

from pydantic import Field, model_validator

from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel


class ConnectionIn(FrozenStrictCamelModel, frozen=True):
    """The connection and the switch of the insert as the admin page saves them.

    ``token`` is write-only. Without it the stored token stays. ``clearToken`` removes
    the stored token. ``publicUrl`` is the address for links; empty means the links use
    ``baseUrl`` (spec 002844).
    """

    base_url: str | None = Field(default=None, alias="baseUrl", max_length=2000)
    public_url: str | None = Field(default=None, alias="publicUrl", max_length=2000)
    token: str | None = Field(default=None, min_length=1, max_length=500)
    clear_token: bool = Field(default=False, alias="clearToken")
    insert_enabled: bool = Field(default=False, alias="insertEnabled")
    import_enabled: bool = Field(default=False, alias="importEnabled")
    import_tag_inbox: int | None = Field(default=None, alias="importTagInbox", gt=0)
    import_tag_done: int | None = Field(default=None, alias="importTagDone", gt=0)
    import_tag_refused: int | None = Field(default=None, alias="importTagRefused", gt=0)
    import_interval: int = Field(default=5, alias="importInterval", ge=1, le=1440)
    import_batch: int = Field(default=20, alias="importBatch", ge=1, le=500)

    @model_validator(mode="after")
    def _one_token_change(self) -> Self:
        if self.token is not None and self.clear_token:
            raise ValueError("give a token or clear it, not both")
        return self


class ConnectionOut(FrozenCamelModel, frozen=True):
    """The connection without its token (spec 002515).

    ``tokenSet`` tells only whether a token is stored. ``allowedHosts`` are the hosts
    of the deploy setting, so the page can say which address the server accepts.
    """

    base_url: str | None = Field(default=None, serialization_alias="baseUrl")
    public_url: str | None = Field(default=None, serialization_alias="publicUrl")
    token_set: bool = Field(serialization_alias="tokenSet")
    insert_enabled: bool = Field(serialization_alias="insertEnabled")
    allowed_hosts: tuple[str, ...] = Field(serialization_alias="allowedHosts")
    import_enabled: bool = Field(default=False, serialization_alias="importEnabled")
    import_tag_inbox: int | None = Field(default=None, serialization_alias="importTagInbox")
    import_tag_done: int | None = Field(default=None, serialization_alias="importTagDone")
    import_tag_refused: int | None = Field(default=None, serialization_alias="importTagRefused")
    import_interval: int = Field(default=5, serialization_alias="importInterval")
    import_batch: int = Field(default=20, serialization_alias="importBatch")


class TagOut(FrozenCamelModel, frozen=True):
    """One tag of Paperless for the fields of the scan import (spec 003461)."""

    id: int
    name: str


class ImportRefusalOut(FrozenCamelModel, frozen=True):
    """One refused scan of the import (spec 003473). ``url`` opens it in Paperless."""

    paperless_id: int = Field(serialization_alias="paperlessId")
    code: str | None = None
    processed_at: datetime = Field(serialization_alias="processedAt")
    url: str | None = None


class ImportStateOut(FrozenCamelModel, frozen=True):
    """The last run of the scan import and the last 20 refused scans (spec 003473).

    ``startedAt`` is None before the first run. ``error`` is the code of the error of the
    last run.
    """

    started_at: datetime | None = Field(default=None, serialization_alias="startedAt")
    accepted: int = 0
    refused: int = 0
    error: str | None = None
    refusals: tuple[ImportRefusalOut, ...] = ()


class ConnectionTestOut(FrozenCamelModel, frozen=True):
    """The result of the connection test. ``error`` is the cause code of a failure."""

    ok: bool
    error: str | None = None


class InsertStateOut(FrozenCamelModel, frozen=True):
    """Whether the parts that a person with `org.integration.paperless.use` uses are on.

    ``enabled`` is the insert `Aus Paperless einfügen` (spec 002512). ``linkEnabled``
    tells whether the links with a Paperless end are on (spec 002762).
    """

    enabled: bool
    link_enabled: bool = Field(default=False, serialization_alias="linkEnabled")


class DocumentHitOut(FrozenCamelModel, frozen=True):
    """One hit of the Paperless search (spec 002534)."""

    document_id: int = Field(serialization_alias="documentId")
    title: str
    document_type: str | None = Field(default=None, serialization_alias="documentType")
    created: date | None = None


class InsertIn(FrozenStrictCamelModel, frozen=True):
    """The pick of the Paperless search: the number of the document to copy."""

    document_id: int = Field(alias="documentId", gt=0)
