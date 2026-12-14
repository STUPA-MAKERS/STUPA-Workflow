"""API schemas for the application-types module.

`name` is the i18n label resolved for `lang`. The frontend consumes a ready
string, not the raw `*_i18n` map.
"""

from __future__ import annotations

from uuid import UUID

from pydantic import ConfigDict, Field

from app.shared.i18n import DEFAULT_LANG, Lang
from app.shared.paging import PageParams
from app.shared.schemas import FrozenCamelModel


class ApplicationTypeListQuery(PageParams, frozen=True):
    """Query parameters of the list route: paging and `lang`.

    `extra="forbid"` rejects an unknown query parameter with 422 instead of a
    silent ignore. The cap on `offset` is the int4 maximum, so the DB OFFSET
    cannot overflow into a 500.

    The `offset` cap is an overflow guard, not a business page limit. The `Lang` pattern
    rejects an invalid value such as `lang=null` with 422 instead of ignoring it.
    """

    model_config = ConfigDict(extra="forbid")

    offset: int = Field(default=0, ge=0, le=2_147_483_647)
    lang: Lang = DEFAULT_LANG


class ApplicationTypeListItem(FrozenCamelModel, frozen=True):
    """One application type in the list.

    `key` is public, because the apply URL names the type by its key (spec 001172).
    `gremiumId` is admin-only and stays `null` without the permission.

    `active` means that the type accepts a submission, because an active form version
    exists.
    """

    id: UUID
    name: str
    has_budget: bool = Field(alias="hasBudget")
    active: bool
    active_form_version_id: UUID | None = Field(default=None, alias="activeFormVersionId")
    key: str
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    #: The group in step 1 of the apply wizard (spec 001181); `null` = "Weitere Anträge".
    group_id: UUID | None = Field(default=None, alias="groupId")
    #: The audience of the type holds the caller (spec 003451). Only a holder of a
    #: permission of ``SEE_ALL_PERMISSIONS`` gets an entry with ``false``.
    usable: bool = True


class ApplicationTypeGroupQuery(FrozenCamelModel, frozen=True):
    """Query parameters of the group list: only `lang`."""

    model_config = ConfigDict(extra="forbid")

    lang: Lang = DEFAULT_LANG


class ApplicationTypeGroupItem(FrozenCamelModel, frozen=True):
    """A group of Antragsarten for step 1 of the apply wizard (spec 001181).

    `name` and `text` are resolved for `lang` with German as the fallback. `text` is
    Markdown and can be empty.
    """

    id: UUID
    name: str
    text: str
