"""Worker (worker/main.py) unit coverage: ping and the budget rollup refresh."""

from __future__ import annotations

from typing import Any

import pytest

from tests._support.auth_fakes import FakeSession
from worker.main import (
    WorkerSettings,
    ping,
    process_deadlines,
    process_retention,
    purge_draft_attachments,
    refresh_budget_stats,
    scheduled_backup,
)


@pytest.mark.asyncio
async def test_ping_returns_pong() -> None:
    assert await ping({}) == "pong"


def test_worker_settings_registers_tasks() -> None:
    """Register every task and every cron job of the worker.

    The cron jobs are the nightly budget rollup, the deadline scan every minute, the hourly
    task reminders, the daily DSGVO retention, the nightly backup, the hourly draft purge,
    the nightly audit-chain check, the hourly heal of the public protocols, the daily to-do
    archive, the hourly draft reminders, the pretix read every 15 minutes, the hourly
    Mollie read, the rerender of the marked documents every five minutes and the
    examination of the scans every minute and the scan import from Paperless every minute.
    The three jobs of the feature Personal are the daily retention of the staff data, the
    daily preset of the free days and the hourly end of open entries.
    """
    assert ping in WorkerSettings.functions
    assert refresh_budget_stats in WorkerSettings.functions
    assert process_deadlines in WorkerSettings.functions
    assert process_retention in WorkerSettings.functions
    assert purge_draft_attachments in WorkerSettings.functions
    assert WorkerSettings.redis_settings is not None
    assert len(WorkerSettings.cron_jobs) == 21
    from worker.documents import examine_scans

    assert examine_scans in WorkerSettings.functions
    assert any(job.coroutine is examine_scans for job in WorkerSettings.cron_jobs)
    from worker.event_sales import read_mollie_money, read_pretix_sales

    assert read_pretix_sales in WorkerSettings.functions
    assert any(job.coroutine is read_mollie_money for job in WorkerSettings.cron_jobs)
    from worker.drafts import process_draft_reminders

    assert process_draft_reminders in WorkerSettings.functions
    assert any(job.coroutine is process_draft_reminders for job in WorkerSettings.cron_jobs)
    from worker.calendars import fetch_external_calendars

    assert fetch_external_calendars in WorkerSettings.functions
    assert any(job.coroutine is fetch_external_calendars for job in WorkerSettings.cron_jobs)
    from worker.todos import archive_done_todos

    assert archive_done_todos in WorkerSettings.functions
    assert any(job.coroutine is archive_done_todos for job in WorkerSettings.cron_jobs)
    names = {getattr(f, "__name__", str(f)) for f in WorkerSettings.functions}
    assert not any("ticket" in name for name in names)
    from worker.protocol import backfill_public_protocols, heal_public_protocols

    assert backfill_public_protocols in WorkerSettings.functions
    assert any(job.coroutine is heal_public_protocols for job in WorkerSettings.cron_jobs)
    assert any(job.coroutine is purge_draft_attachments for job in WorkerSettings.cron_jobs), (
        "the hourly draft purge must be scheduled"
    )
    assert any(job.coroutine is scheduled_backup for job in WorkerSettings.cron_jobs), (
        "the nightly backup must be scheduled"
    )


class _SessionCM:
    """Wrap a fake session in an async context manager."""

    def __init__(self, session: FakeSession) -> None:
        self.session = session

    async def __aenter__(self) -> FakeSession:
        return self.session

    async def __aexit__(self, *exc: object) -> None:
        return None


@pytest.mark.asyncio
async def test_refresh_budget_stats_uses_injected_sessionmaker() -> None:
    """Refresh the budget stats through the injected sessionmaker.

    ``BudgetStatsService.refresh`` runs two REFRESH statements and one commit.
    """
    session = FakeSession()
    ctx: dict[str, Any] = {"budget_sessionmaker": lambda: _SessionCM(session)}
    assert await refresh_budget_stats(ctx) == "ok"
    assert session.committed == 1
