"""The permission catalogue holds exactly the keys of spec 003537 in the form of spec 003593."""

from __future__ import annotations

import re

from app.shared.permissions import (
    IMPLIED_PERMISSIONS,
    ORGANISATION_PERMISSIONS,
    PERMISSION_CATALOGUE,
    PERMISSION_SCOPE,
    TEAM_PERMISSIONS,
)

#: The 16 keys of the scope ``team`` (spec 003537).
_TEAM = {
    "team.view",
    "team.role.manage",
    "team.info.edit",
    "team.member.notify",
    "team.meeting.view",
    "team.meeting.edit",
    "team.meeting.run",
    "team.meeting.delete_final",
    "team.vote.run",
    "team.vote.cast",
    "team.protocol.edit",
    "team.protocol.finalize",
    "team.board.view",
    "team.board.edit",
    "team.board.configure",
    "team.vote.substitute",
}

#: The 59 keys of the scope ``organisation`` (spec 003537).
_ORGANISATION = {
    "org.application.view",
    "org.application.view_all",
    "org.application.status.change",
    "org.application.status.force",
    "org.application.decision.record",
    "org.application.decision.amend",
    "org.application.edit",
    "org.application.edit_locked",
    "org.application.delete",
    "org.application.archive",
    "org.application.create_on_behalf",
    "org.application.type.change",
    "org.application.export",
    "org.finance.budget.view",
    "org.finance.budget.configure",
    "org.finance.booking.manage",
    "org.finance.plan.manage",
    "org.finance.export",
    "org.finance.order.manage",
    "org.finance.invoice.manage",
    "org.calendar.manage",
    "org.calendar.publish",
    "org.document.view",
    "org.document.manage",
    "org.graph.view",
    "org.integration.paperless.use",
    "org.integration.pretix.use",
    "org.integration.mcp.use",
    "org.admin.site.manage",
    "org.admin.feature.manage",
    "org.admin.translation.manage",
    "org.admin.team.manage",
    "org.admin.role.manage",
    "org.admin.office.assign",
    "org.admin.user.manage",
    "org.admin.user.merge",
    "org.admin.user.revoke_groups",
    "org.admin.type.manage",
    "org.admin.type.delete",
    "org.admin.form.manage",
    "org.admin.flow.manage",
    "org.admin.status.manage",
    "org.admin.deadline.manage",
    "org.admin.cd_variant.manage",
    "org.admin.doc_template.manage",
    "org.admin.integration.manage",
    "org.admin.calendar.manage",
    "org.admin.notification.manage",
    "org.admin.webhook.manage",
    "org.admin.staff.manage",
    "org.staff.absence.view",
    "org.staff.approve",
    "org.staff.manage",
    "org.audit.view",
    "org.audit.revert",
    "org.privacy.erase",
    "org.privacy.export",
    "org.admin.privacy.manage",
    "org.backup.manage",
}

_SEGMENT = re.compile(r"[a-z]+(_[a-z]+)*")
_AREAS = {
    "application",
    "finance",
    "calendar",
    "document",
    "graph",
    "integration",
    "admin",
    "audit",
    "privacy",
    "backup",
    "staff",
}
_VERBS = {
    "view",
    "edit",
    "configure",
    "manage",
    "create",
    "delete",
    "export",
    "use",
    "amend",
    "approve",
    "archive",
    "assign",
    "cast",
    "change",
    "erase",
    "finalize",
    "force",
    "merge",
    "notify",
    "publish",
    "record",
    "revert",
    "revoke",
    "run",
    "substitute",
}


def test_the_catalogue_holds_the_keys_of_the_two_tables() -> None:
    """(spec 003537): 16 keys of the scope team, 59 of the scope organisation, no other."""
    assert len(_TEAM) == 16
    assert len(_ORGANISATION) == 59
    assert len(TEAM_PERMISSIONS) == 16
    assert len(ORGANISATION_PERMISSIONS) == 59
    assert set(TEAM_PERMISSIONS) == _TEAM
    assert set(ORGANISATION_PERMISSIONS) == _ORGANISATION
    assert len(PERMISSION_CATALOGUE) == 75
    assert set(PERMISSION_CATALOGUE) == _TEAM | _ORGANISATION
    assert "team.create" not in PERMISSION_CATALOGUE
    assert "team.manage" not in PERMISSION_CATALOGUE
    assert {PERMISSION_SCOPE[key] for key in _TEAM} == {"team"}
    assert {PERMISSION_SCOPE[key] for key in _ORGANISATION} == {"organisation"}


def _problems(key: str) -> list[str]:
    """Return what breaks the form of spec 003593 in one key."""
    segments = key.split(".")
    scope = PERMISSION_SCOPE[key]
    found: list[str] = []
    if any(not _SEGMENT.fullmatch(segment) for segment in segments):
        found.append("segment")
    if scope == "team":
        if segments[0] != "team" or len(segments) not in (2, 3):
            found.append("form of a team key")
    else:
        if segments[0] != "org" or len(segments) not in (3, 4):
            found.append("form of an organisation key")
        elif segments[1] not in _AREAS:
            found.append("area")
    verb = segments[-1].split("_")[0]
    if verb not in _VERBS:
        found.append("verb")
    return found


def test_each_key_names_its_scope_its_object_and_its_action() -> None:
    """(spec 003593): the segments, the first segment, the area and the verb of each key."""
    bad = {key: found for key in PERMISSION_CATALOGUE if (found := _problems(key))}
    assert bad == {}


def test_no_key_uses_read_or_write() -> None:
    """(spec 003593): no key has the verb ``read`` or ``write``."""
    verbs = {key.rsplit(".", 1)[-1].split("_")[0] for key in PERMISSION_CATALOGUE}
    assert not verbs & {"read", "write"}


def test_no_key_is_the_start_of_a_different_key() -> None:
    """(spec 003593): no key is the start of a different key."""
    starts = [
        (key, other)
        for key in PERMISSION_CATALOGUE
        for other in PERMISSION_CATALOGUE
        if other != key and other.startswith(f"{key}.")
    ]
    assert starts == []


def test_the_implied_keys_are_keys_of_the_scope_team() -> None:
    """(spec 003577): each key of the table is a key of the catalogue of the scope team."""
    for key, implied in IMPLIED_PERMISSIONS.items():
        assert PERMISSION_SCOPE[key] == "team"
        assert PERMISSION_SCOPE[implied] == "team"
