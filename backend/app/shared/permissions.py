"""Permission catalogue: the single source of the keys that a role can hold (spec 003537).

Each key has one scope (spec 003517):

- ``team``: the key acts in the team of the role. A role of the root team gives it in
  every team (spec 003538). ``vote.cast`` and ``delegation.substitute`` never go on a
  role of the root team.
- ``organisation``: the key acts on the whole platform. Only a role of the root team
  holds it; the ``admin`` role holds these keys by rows, like any other role.

A write key implies its read key (``IMPLIED_PERMISSIONS``), so a role with
``todo.write`` also reads. The German and English names of each key are in spec 003017.
The frontend mirrors this list only for the UI; the server checks every right.
"""

from __future__ import annotations

#: The keys of the scope ``team`` (spec 003537). Such a key acts in the team of its role,
#: and in each team when the role belongs to the root team (spec 003538).
TEAM_PERMISSIONS: tuple[str, ...] = (
    "team.view",
    "team.roles",
    "info.write",
    "members.notify",
    "meeting.view",
    "agenda.write",
    "session.manage",
    "meeting.delete_finalized",
    "vote.manage",
    "vote.cast",
    "protocol.write",
    "protocol.finalize",
    "todo.read",
    "todo.write",
    "todo.configure",
    "delegation.substitute",
)

#: The keys of the scope ``organisation`` (spec 003537).
ORGANISATION_PERMISSIONS: tuple[str, ...] = (
    "application.read",
    "application.read_all",
    "application.transition",
    "application.force_status",
    "application.record_decision",
    "application.amend_decision",
    "application.manage",
    "application.edit_any",
    "application.delete",
    "application.archive",
    "application.create_on_behalf",
    "application.change_type",
    "application.export",
    "budget.view",
    "budget.structure",
    "budget.book",
    "budget.plan.set_state",
    "finance.export",
    "order.manage",
    "invoice.manage",
    "calendar.manage",
    "calendar.publish",
    "document.view",
    "document.manage",
    "graph.view",
    "paperless.use",
    "pretix.use",
    "mcp.use",
    "admin.site",
    "admin.features",
    "admin.translations",
    "admin.teams",
    "admin.roles",
    "admin.offices",
    "admin.users",
    "admin.users.merge",
    "admin.users.revoke_groups",
    "admin.types",
    "admin.types_delete",
    "form.configure",
    "flow.configure",
    "admin.statuses",
    "admin.deadlines",
    "admin.cd_variants",
    "admin.documents",
    "admin.integrations",
    "admin.notifications",
    "webhook.manage",
    "audit.read",
    "audit.verify",
    "audit.revert",
    "privacy.erase",
    "privacy.export",
    "admin.privacy",
    "backup.manage",
    "org.staff.absence.view",
    "org.staff.approve",
    "org.staff.manage",
    "org.admin.staff.manage",
)

#: The keys of the scope ``organisation`` that the role ``admin`` of the root team does
#: not hold by default: a person with the right to change roles gives them (spec 003539,
#: 003601).
ADMIN_OPTIONAL_PERMISSIONS: frozenset[str] = frozenset(
    {"org.staff.absence.view", "org.staff.approve", "org.staff.manage"}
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
    "todo.write": "todo.read",
    "todo.configure": "todo.read",
    "agenda.write": "meeting.view",
    "session.manage": "meeting.view",
    "meeting.delete_finalized": "meeting.view",
    "vote.manage": "meeting.view",
    "vote.cast": "meeting.view",
    "protocol.write": "meeting.view",
    "protocol.finalize": "meeting.view",
    "delegation.substitute": "meeting.view",
}

#: Team keys that a role of the root team must not hold (spec 003578).
ROOT_FORBIDDEN_PERMISSIONS: frozenset[str] = frozenset({"vote.cast", "delegation.substitute"})

#: Team keys that only ``admin.offices`` or ``admin.roles`` assign and that ``team.roles``
#: does not put on a role (specs 003506, 003546).
VOTING_PERMISSIONS: frozenset[str] = frozenset({"vote.cast", "delegation.substitute"})


def with_implied(perms: set[str] | frozenset[str]) -> set[str]:
    """Return ``perms`` with the read key of each write key (spec 003577)."""
    return set(perms) | {IMPLIED_PERMISSIONS[p] for p in perms if p in IMPLIED_PERMISSIONS}


#: The permission that edits each status list (spec 003580).
STATUS_LIST_PERMISSIONS: dict[str, str] = {
    "order": "admin.statuses",
    "event": "admin.statuses",
}
