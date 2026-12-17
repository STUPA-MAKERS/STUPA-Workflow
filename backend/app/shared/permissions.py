"""Permission catalogue: the single source of the keys that a role can hold (spec 003537).

Each key has one scope (spec 003517):

- ``team``: the key acts in the team of the role. A role of the root team gives it in
  every team (spec 003538). ``team.vote.cast`` and ``team.vote.substitute`` never go on
  a role of the root team.
- ``organisation``: the key acts on the whole platform. Only a role of the root team
  holds it; the ``admin`` role holds these keys by rows, like any other role.

Each key has the form of spec 003593: ``team.…`` for the scope ``team`` and ``org.…``
for the scope ``organisation``.

A write key implies its read key (``IMPLIED_PERMISSIONS``), so a role with
``team.board.edit`` also reads. The German and English names of each key are in spec 003017.
The frontend mirrors this list only for the UI; the server checks every right.
"""

from __future__ import annotations

#: The keys of the scope ``team`` (spec 003537). Such a key acts in the team of its role,
#: and in each team when the role belongs to the root team (spec 003538).
TEAM_PERMISSIONS: tuple[str, ...] = (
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
)

#: The keys of the scope ``organisation`` (spec 003537).
ORGANISATION_PERMISSIONS: tuple[str, ...] = (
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
)

#: The one catalogue: each key once, the team keys first (spec 003537).
PERMISSION_CATALOGUE: tuple[str, ...] = TEAM_PERMISSIONS + ORGANISATION_PERMISSIONS

#: The scope of each key.
PERMISSION_SCOPE: dict[str, str] = {
    **dict.fromkeys(TEAM_PERMISSIONS, "team"),
    **dict.fromkeys(ORGANISATION_PERMISSIONS, "organisation"),
}

#: A key that writes includes the key that reads (spec 003577).
IMPLIED_PERMISSIONS: dict[str, str] = {
    "team.board.edit": "team.board.view",
    "team.board.configure": "team.board.view",
    "team.meeting.edit": "team.meeting.view",
    "team.meeting.run": "team.meeting.view",
    "team.meeting.delete_final": "team.meeting.view",
    "team.vote.run": "team.meeting.view",
    "team.vote.cast": "team.meeting.view",
    "team.protocol.edit": "team.meeting.view",
    "team.protocol.finalize": "team.meeting.view",
    "team.vote.substitute": "team.meeting.view",
}

#: Team keys that a role of the root team must not hold (spec 003578).
ROOT_FORBIDDEN_PERMISSIONS: frozenset[str] = frozenset({"team.vote.cast", "team.vote.substitute"})

#: Team keys that only ``org.admin.office.assign`` or ``org.admin.role.manage`` assign and
#: that ``team.role.manage`` does not put on a role (specs 003506, 003546).
VOTING_PERMISSIONS: frozenset[str] = frozenset({"team.vote.cast", "team.vote.substitute"})


#: Organisation keys that the role ``admin`` of the root team holds only when a person
#: with ``org.admin.role.manage`` gives them (spec 003539).
ADMIN_OPTIONAL_PERMISSIONS: frozenset[str] = frozenset(
    {"org.staff.absence.view", "org.staff.approve", "org.staff.manage"}
)

#: The keys that had the start ``admin.`` before the key form of spec 003593. Only
#: ``org.admin.role.manage`` assigns a role that holds one of them (spec 003547). The
#: other keys of the area ``admin`` are not in the set, so the rename moved no right.
ADMIN_ASSIGN_GUARDED_PERMISSIONS: frozenset[str] = frozenset(
    {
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
        "org.admin.status.manage",
        "org.admin.deadline.manage",
        "org.admin.cd_variant.manage",
        "org.admin.doc_template.manage",
        "org.admin.integration.manage",
        "org.admin.notification.manage",
        "org.admin.privacy.manage",
    }
)


def with_implied(perms: set[str] | frozenset[str]) -> set[str]:
    """Return ``perms`` with the read key of each write key (spec 003577)."""
    return set(perms) | {IMPLIED_PERMISSIONS[p] for p in perms if p in IMPLIED_PERMISSIONS}


#: The permission that edits each status list (spec 003580).
STATUS_LIST_PERMISSIONS: dict[str, str] = {
    "order": "org.admin.status.manage",
    "event": "org.admin.status.manage",
}
