"""API models of the Mollie integration."""

from __future__ import annotations

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel


class ConnectionIn(FrozenStrictCamelModel, frozen=True):
    """The connection and its fields as the admin page saves them.

    ``token`` is write-only. Without it the stored token stays. ``clearToken`` removes it.
    """

    token: str | None = Field(default=None, min_length=1, max_length=500)
    clear_token: bool = Field(default=False, alias="clearToken")
    fee_budget_id: UUID | None = Field(default=None, alias="feeBudgetId")
    unassigned_budget_id: UUID | None = Field(default=None, alias="unassignedBudgetId")
    text_fees: str | None = Field(default=None, alias="textFees", max_length=200)
    text_unassigned: str | None = Field(default=None, alias="textUnassigned", max_length=200)
    text_refund: str | None = Field(default=None, alias="textRefund", max_length=200)
    text_chargeback: str | None = Field(default=None, alias="textChargeback", max_length=200)

    @model_validator(mode="after")
    def _one_token_change(self) -> Self:
        if self.token is not None and self.clear_token:
            raise ValueError("give a token or clear it, not both")
        return self


class ReadErrorOut(FrozenCamelModel, frozen=True):
    """The cause of one failed part of the newest read (spec 003094)."""

    part: str
    cause: str


class ConnectionOut(FrozenCamelModel, frozen=True):
    """The connection without its token (spec 003101).

    The names of the cost centres let a reader without `org.finance.booking.manage` see the fields
    read-only (spec 003251).
    """

    token_set: bool = Field(serialization_alias="tokenSet")
    organization: str | None = None
    fee_budget_id: UUID | None = Field(default=None, serialization_alias="feeBudgetId")
    unassigned_budget_id: UUID | None = Field(
        default=None, serialization_alias="unassignedBudgetId"
    )
    fee_budget_name: str | None = Field(default=None, serialization_alias="feeBudgetName")
    unassigned_budget_name: str | None = Field(
        default=None, serialization_alias="unassignedBudgetName"
    )
    read_ok_at: datetime | None = Field(default=None, serialization_alias="readOkAt")
    read_errors: tuple[ReadErrorOut, ...] = Field(default=(), serialization_alias="readErrors")
    text_fees: str | None = Field(default=None, serialization_alias="textFees")
    text_unassigned: str | None = Field(default=None, serialization_alias="textUnassigned")
    text_refund: str | None = Field(default=None, serialization_alias="textRefund")
    text_chargeback: str | None = Field(default=None, serialization_alias="textChargeback")


class ConnectionTestOut(FrozenCamelModel, frozen=True):
    """The result of a connection test with the name of the organization."""

    ok: bool
    error: str | None = None
    name: str | None = None
