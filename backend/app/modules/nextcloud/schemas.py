"""API models of the Nextcloud integration."""

from __future__ import annotations

from pydantic import Field

from app.shared.schemas import FrozenCamelModel


class AccountOut(FrozenCamelModel, frozen=True):
    """One allowed cloud on the account page, with the account of the person in it."""

    cloud_key: str = Field(serialization_alias="cloudKey")
    cloud_name: str = Field(serialization_alias="cloudName")
    cloud_url: str = Field(serialization_alias="cloudUrl")
    linked: bool
    user_id: str | None = Field(default=None, serialization_alias="userId")
    display_name: str | None = Field(default=None, serialization_alias="displayName")
    reconnect: bool = False


class ConnectOut(FrozenCamelModel, frozen=True):
    """The address of the consent page of the cloud."""

    authorize_url: str = Field(serialization_alias="authorizeUrl")
