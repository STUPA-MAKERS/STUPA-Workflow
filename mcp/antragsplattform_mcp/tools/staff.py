"""Staff tools: the own working time and absences of the feature Personal (`/staff`).

A token acts in the feature only with the opt-in scope `staff:use`, and only on the own
data of its person: the time entries, the clock, the absences and requests, the months
and the balances (spec 003631). It also reads who is absent when the person holds
`org.staff.absence.view`. A person without an employment and without that key gets 404
from each tool, and so does each person while the feature is off.

No tool decides on a request, signs a month off, returns a month, reads or changes the
staff data of a different person or changes the settings: the platform answers 403 to
each agent token there (spec 001201).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from ._common import ToolGroup, api, params
from .meetings import download_to

group = ToolGroup()


@group.tool
async def staff_me() -> dict:
    """Return what the caller is in the feature Personal.

    The answer has the own employment (`employment`, null without one) with its id, and
    the flags of the keys. Take `employment.id` as `employment_id` of the other tools.
    """
    return await api().get("/staff/me")


@group.tool
async def staff_hints() -> dict:
    """Return the optional text of each mark from the settings (`hints`, by the mark)."""
    return await api().get("/staff/hints")


@group.tool
async def staff_employment_get(employment_id: str) -> dict:
    """Return the own employment: the value sets, the start values and the balances."""
    return await api().get(f"/staff/employments/{employment_id}")


@group.tool
async def staff_clock_in() -> dict:
    """Start a time entry of the caller now; 409 while an entry is open."""
    return await api().post("/staff/clock/in")


@group.tool
async def staff_clock_out() -> dict:
    """End the open time entry of the caller now; 409 without an open entry."""
    return await api().post("/staff/clock/out")


def _entry(
    begins_at: str,
    ends_at: str | None,
    break_minutes: int,
    remark: str | None,
    reason: str | None,
) -> dict:
    return params(
        beginsAt=begins_at,
        endsAt=ends_at,
        breakMinutes=break_minutes,
        remark=remark,
        reason=reason,
    )


@group.tool
async def staff_entry_add(
    employment_id: str,
    begins_at: str,
    ends_at: str | None = None,
    break_minutes: int = 0,
    remark: str | None = None,
    reason: str | None = None,
) -> dict:
    """Add a time entry to the own employment.

    `begins_at` and `ends_at` are ISO 8601 times with an offset. An entry that overlaps a
    different entry gets 409. A closed month takes the entry only with a `reason`, and
    a signed-off month takes none.
    """
    return await api().post(
        f"/staff/employments/{employment_id}/entries",
        json=_entry(begins_at, ends_at, break_minutes, remark, reason),
    )


@group.tool
async def staff_entry_update(
    entry_id: str,
    begins_at: str,
    ends_at: str | None = None,
    break_minutes: int = 0,
    remark: str | None = None,
    reason: str | None = None,
) -> dict:
    """Change an own time entry; the body replaces each field of the entry."""
    return await api().patch(
        f"/staff/entries/{entry_id}",
        json=_entry(begins_at, ends_at, break_minutes, remark, reason),
    )


@group.tool
async def staff_entry_delete(entry_id: str, reason: str | None = None) -> None:
    """Delete an own time entry; a closed month needs a `reason`."""
    await api().post(f"/staff/entries/{entry_id}/delete", json=params(reason=reason))


@group.tool
async def staff_month_list(employment_id: str, year: int) -> list:
    """List the months of a year of the own employment with their state and sums."""
    return await api().get(f"/staff/employments/{employment_id}/months", params={"year": year})


@group.tool
async def staff_month_get(employment_id: str, year: int, month: int) -> dict:
    """Return one own month: each day with its entries, absences, sums and marks."""
    return await api().get(f"/staff/employments/{employment_id}/months/{year}/{month}")


@group.tool
async def staff_month_close(employment_id: str, year: int, month: int) -> dict:
    """Close the own month, so a holder of `org.staff.approve` can sign it off."""
    return await api().post(f"/staff/employments/{employment_id}/months/{year}/{month}/close")


@group.tool
async def staff_year_export(
    employment_id: str, year: int, target_path: str, overwrite: bool = False
) -> dict:
    """Save the own year as an `.xlsx` file: one sheet per month with the days and sums."""
    return await download_to(
        "GET",
        f"/staff/employments/{employment_id}/export/{year}.xlsx",
        target_path,
        overwrite=overwrite,
        fallback=f"staff-{year}.xlsx",
    )


@group.tool
async def staff_kind_list() -> list:
    """List the kinds of absences that the caller can use (`id`, `name`, `needsDecision`)."""
    return await api().get("/staff/kinds")


@group.tool
async def staff_absent_list(first: str, last: str) -> list:
    """List who is absent between two days (`YYYY-MM-DD`): the name and the span only.

    Requires `org.staff.absence.view`. The answer never has the kind or a remark.
    """
    return await api().get("/staff/absent", params={"first": first, "last": last})


@group.tool
async def staff_absence_list(employment_id: str, year: int) -> list:
    """List the absences and the requests of the own employment in a year."""
    return await api().get(f"/staff/employments/{employment_id}/absences", params={"year": year})


def _absence(
    kind_id: str,
    first_day: str,
    last_day: str,
    first_half: bool,
    last_half: bool,
    remark: str | None,
) -> dict:
    return params(
        kindId=kind_id,
        firstDay=first_day,
        lastDay=last_day,
        firstHalf=first_half,
        lastHalf=last_half,
        remark=remark,
    )


@group.tool
async def staff_absence_preview(
    employment_id: str,
    kind_id: str,
    first_day: str,
    last_day: str,
    first_half: bool = False,
    last_half: bool = False,
) -> dict:
    """Return the work days of a span and the balance after a request, without a write."""
    return await api().post(
        f"/staff/employments/{employment_id}/absences/preview",
        json=_absence(kind_id, first_day, last_day, first_half, last_half, None),
    )


@group.tool
async def staff_absence_create(
    employment_id: str,
    kind_id: str,
    first_day: str,
    last_day: str,
    first_half: bool = False,
    last_half: bool = False,
    remark: str | None = None,
) -> dict:
    """Send a request for an absence of the own employment.

    Only a kind with `needsDecision` works: an employee sends a request, and a person
    with `org.staff.approve` decides on it in the browser. Half a day is possible only
    on the first and on the last day.
    """
    return await api().post(
        f"/staff/employments/{employment_id}/absences",
        json=_absence(kind_id, first_day, last_day, first_half, last_half, remark),
    )


@group.tool
async def staff_absence_get(absence_id: str) -> dict:
    """Return one own absence or request with its state and its decision."""
    return await api().get(f"/staff/absences/{absence_id}")


@group.tool
async def staff_absence_withdraw(absence_id: str) -> dict:
    """Withdraw an own request that is still open."""
    return await api().post(f"/staff/absences/{absence_id}/withdraw")


@group.tool
async def staff_absence_cancel(absence_id: str, reason: str | None = None) -> dict:
    """Cancel an own approved absence before its first day."""
    return await api().post(f"/staff/absences/{absence_id}/cancel", json=params(reason=reason))


def register(mcp: FastMCP) -> None:
    """Register the staff tools on the shared FastMCP instance."""
    group.register(mcp)
