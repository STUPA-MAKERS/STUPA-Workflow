"""ORM model of the runs of the pretix and Mollie integrations."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SalesSyncState(Base):
    """The state of the runs (single row id=1).

    Attributes:
        manual_run_at: The start of the newest run by the action `Daten abrufen` or
            `Aktualisieren`. A second manual run within one minute answers 429
            (spec 003104).
    """

    __tablename__ = "sales_sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    manual_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)
