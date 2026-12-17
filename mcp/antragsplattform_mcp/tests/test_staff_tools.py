"""(spec 003631): the staff tools send the requests of the own data, and none decides."""

from __future__ import annotations

import asyncio

import pytest

from antragsplattform_mcp.tests.test_todo_card_parts import _FakeApi
from antragsplattform_mcp.tools import _common, staff


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> _FakeApi:
    fake = _FakeApi()
    monkeypatch.setattr(_common, "_client", fake)
    return fake


def test_the_time_tools_send_the_requests_of_the_own_entries(fake_api: _FakeApi) -> None:
    """An agent records the time of its person and closes the month."""
    asyncio.run(staff.staff_me())
    asyncio.run(staff.staff_clock_in())
    asyncio.run(staff.staff_clock_out())
    asyncio.run(staff.staff_entry_add("e1", "2026-06-10T08:00:00+02:00", break_minutes=30))
    asyncio.run(
        staff.staff_entry_update(
            "t1", "2026-06-10T08:00:00+02:00", "2026-06-10T16:00:00+02:00", 45, reason="late"
        )
    )
    asyncio.run(staff.staff_entry_delete("t1"))
    asyncio.run(staff.staff_month_close("e1", 2026, 6))
    assert fake_api.calls == [
        ("GET", "/staff/me", None),
        ("POST", "/staff/clock/in", None),
        ("POST", "/staff/clock/out", None),
        (
            "POST",
            "/staff/employments/e1/entries",
            {"beginsAt": "2026-06-10T08:00:00+02:00", "breakMinutes": 30},
        ),
        (
            "PATCH",
            "/staff/entries/t1",
            {
                "beginsAt": "2026-06-10T08:00:00+02:00",
                "endsAt": "2026-06-10T16:00:00+02:00",
                "breakMinutes": 45,
                "reason": "late",
            },
        ),
        ("POST", "/staff/entries/t1/delete", {}),
        ("POST", "/staff/employments/e1/months/2026/6/close", None),
    ]


def test_the_absence_tools_send_a_request_and_withdraw_it(fake_api: _FakeApi) -> None:
    """An agent prepares a request for its person; the decision stays with a person."""
    asyncio.run(staff.staff_absence_preview("e1", "k1", "2026-07-01", "2026-07-03"))
    asyncio.run(staff.staff_absence_create("e1", "k1", "2026-07-01", "2026-07-03", last_half=True))
    asyncio.run(staff.staff_absence_withdraw("a1"))
    asyncio.run(staff.staff_absence_cancel("a1", "ill"))
    body = {
        "kindId": "k1",
        "firstDay": "2026-07-01",
        "lastDay": "2026-07-03",
        "firstHalf": False,
        "lastHalf": False,
    }
    assert fake_api.calls == [
        ("POST", "/staff/employments/e1/absences/preview", body),
        ("POST", "/staff/employments/e1/absences", {**body, "lastHalf": True}),
        ("POST", "/staff/absences/a1/withdraw", None),
        ("POST", "/staff/absences/a1/cancel", {"reason": "ill"}),
    ]


def test_no_tool_decides_signs_off_or_changes_the_settings() -> None:
    """No tool name stands for a decision, a sign-off, a return or the settings."""
    names = {fn.__name__ for fn in staff.group._fns}
    assert not {n for n in names if any(w in n for w in ("approve", "reject", "sign", "return"))}
    assert not {n for n in names if "setting" in n or "employment_create" in n}
    assert "staff_absent_list" in names
