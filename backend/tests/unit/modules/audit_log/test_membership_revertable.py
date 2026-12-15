"""Unit: the audit log flags a membership change by hand as revertable (spec 003551)."""

from __future__ import annotations

from typing import Any

import pytest

from app.modules.audit.actions import AuditAction
from app.modules.audit_log.service import _revertable_without_revision

_TERM = {"roleId": "r", "validFrom": "2026-01-01"}


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({**_TERM, "change": "added"}, True),
        ({**_TERM, "change": "deleted"}, True),
        ({**_TERM, "change": "changed", "oldValidFrom": "2025-01-01"}, True),
        ({**_TERM, "change": "ended", "oldValidFrom": "2025-01-01"}, True),
        ({**_TERM, "change": "ended"}, False),
        ({**_TERM, "change": "started"}, False),
        ({"change": "added", "roleId": "r"}, False),
        ({"change": "added", "validFrom": "2026-01-01"}, False),
    ],
)
def test_membership_entries(data: dict[str, Any], expected: bool) -> None:
    assert _revertable_without_revision(AuditAction.ROLE_CHANGE, data) is expected
