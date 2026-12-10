"""API models of the Paperless integration."""

from __future__ import annotations

from datetime import date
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


class ConnectionTestOut(FrozenCamelModel, frozen=True):
    """The result of the connection test. ``error`` is the cause code of a failure."""

    ok: bool
    error: str | None = None


class InsertStateOut(FrozenCamelModel, frozen=True):
    """Whether the parts that a person with `paperless.use` uses are on.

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
