"""Every authenticated route names a permission in its gate or is on an explicit list.

The rule of the RBAC checks:

- A global permission goes into the route gate: ``require_principal("perm", ...)``,
  ``require_any_permission(...)``, ``require_group(...)`` or ``require_applicant()``.
- A team permission goes through ``app.modules.auth.policy``.
- An object rule (the owner, the team of the object, the minute-taker of the
  meeting) has an authenticated gate only, and the route is on
  ``OBJECT_CHECK_ROUTES``. The value names the policy function that authorizes the
  route. Review this list and the check of each entry on every change to it.

The test reuses the walk of ``test_public_routes``. An authenticated route is a
route with an auth dependency (see ``_is_auth`` there). The test fails for an
authenticated route that names no permission and is not on the list, and for a
stale entry of the list.

Groups of ``OBJECT_CHECK_ROUTES`` that authorize no object:

- Self: the route reads or writes only the data of the caller (``/auth/me``, the
  own grants, preferences, push devices and push switches, calendar feed and avatar, the
  OAuth consent). The public push key is the same for every account.
- Master data: ``GET /api/teams`` serves id, name and variant to any member, and
  the avatar of a principal is the same Gravatar image that the person list shows.
  ``GET /api/calendar/people`` serves id and name of the active accounts to any session
  for the invitation of a person, never an address, and nothing to a scoped token.
  ``GET /api/votes/circular-rules`` serves the least number of days of an
  Umlaufverfahren, one number of the meeting settings, to any session.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, Final

from app.deps import require_any_permission, require_applicant, require_group, require_principal
from tests.unit.test_public_routes import _is_auth, _routes

_LIVE = "MeetingService.assert_can_read"
_EVENT_TEAM = "events.access.event_team_ids (team member, spec 003026)"
_MEETING_WRITE = "MeetingOut.can_write (PermissionOps.can_write)"
_MEETING_MANAGE = "PermissionOps.can_manage (policy.has_team_permission team.meeting.run)"
_MEETING_VOTES = "MeetingOut.can_manage_votes (PermissionOps.can_manage_votes)"
_RUN_VOTE = "VotingService.assert_can_run_vote"
_MANAGE_VOTE = "VotingService.assert_can_manage_vote"
_TODO_READ = "BoardAccess.can_read"
_TODO_WRITE = "BoardAccess.can_write"
_TODO_CONFIGURE = "BoardAccess.can_configure"
_TODO_SCOPE = "BoardAccess.scope"
_TEAM_VIEW = "team_pages.access.require_team (team.view or org.admin.team.manage, spec 003574)"
_DELEGATION_VIEW = "DelegationService._assert_can_view_team"
_PROTOCOL_WRITE = "ProtocolService.authorize_write"
_PROTOCOL_READ = "ProtocolService.authorize_read"
_BUDGET_NODE = "budget.tree_router._require_node_view"
_SELF = "self: the data of the caller only"
_TERMIN_READ = "calendar.rules.can_read (AppointmentService._readable_row)"
_TERMIN_EDIT = "calendar.rules.can_edit"
_STAFF = (
    "StaffService (staff.access.Actor: own employment or a key org.staff.*, else 404, spec 003601)"
)
_STAFF_MANAGE = "StaffService (Actor.manages: org.staff.manage, else 404, spec 003604)"
_STAFF_DECIDE = "StaffService/AbsenceService (Actor.approves, never the own data, spec 003603)"
_STAFF_SETUP = "StaffSetup.__post_init__ (org.admin.staff.manage, else 404, spec 003636)"
_DOCUMENT_MANAGE = (
    "document_pages.router._managed (org.document.manage, or DocumentReader.manages for a "
    "document of the feature Personal, spec 003625)"
)
_ROLE_EDIT = (
    "RoleService._can_edit_roles (team.role.manage in the team or org.admin.role.manage, 003546)"
)
_ROLE_ASSIGN = "RoleService._may_assign (team.role.manage or org.admin.office.assign, spec 003506)"
_STATUS_LIST = "admin.statuses_router._list_admin (STATUS_LIST_PERMISSIONS of the list)"

_TEAM_ADMIN = "TeamService._require_admin (org.admin.team.manage, spec 003565, 003583)"
_TEAM_READ = "team_pages.access.require_team (team.view or org.admin.team.manage, spec 003574)"

_DOCUMENT_READ = (
    "document_pages.reading.DocumentReader (org.document.view or the read of the source, "
    "spec 003304)"
)

OBJECT_CHECK_ROUTES: Final[dict[tuple[str, str], str]] = {
    ("POST", "/api/admin/config-revisions/{revision_id}/restore"): (
        "config_revision.router._require_restore_perm (permission of the entity type)"
    ),
    ("GET", "/api/admin/statuses/{kind}"): _STATUS_LIST,
    ("PUT", "/api/admin/statuses/{kind}"): _STATUS_LIST,
    ("GET", "/api/applications"): "applications.access.principal_reads_all + read_scope_for",
    ("GET", "/api/applications/tasks"): "ApplicationService.list_tasks (read_scope_for)",
    ("POST", "/api/applications/{application_id}/votes"): (
        "VotingService.assert_can_manage_group (manages_votes_in_team)"
    ),
    ("GET", "/api/orders/{order_id}/attachments"): (
        "orders.router._readable (resolve_app_read) and no applicant view"
    ),
    ("GET", "/api/documents"): _DOCUMENT_READ,
    ("GET", "/api/documents/{document_id}"): _DOCUMENT_READ,
    ("GET", "/api/documents/{document_id}/versions"): _DOCUMENT_READ,
    ("GET", "/api/documents/{document_id}/pdf"): _DOCUMENT_READ,
    ("POST", "/api/documents/download"): _DOCUMENT_READ,
    ("GET", "/api/documents/{document_id}/versions/{number}/fields/{index}/image"): _DOCUMENT_READ,
    ("POST", "/api/documents/check"): (
        "each signed-in person; the hits pass DocumentReader (spec 003476)"
    ),
    ("GET", "/api/activity"): "ActivityService sources (resolve_app_read, BoardAccess.can_read, "
    "MeetingRules.assert_can_read)",
    ("GET", "/api/activity/status"): "ActivityService sources, as GET /api/activity",
    ("POST", "/api/activity/seen"): _SELF,
    ("GET", "/api/navigation/status"): "the gate of each mark: list_tasks, TodoService.mine, "
    "MeetingService.any_live (timeline visibility), ActivityService.has_new",
    ("GET", "/api/auth/me"): _SELF,
    ("GET", "/api/auth/me/profile"): _SELF,
    ("GET", "/api/budget-plan-versions/{version_id}/plan"): _BUDGET_NODE,
    ("GET", "/api/budget-plan-versions/{version_id}/readable"): _BUDGET_NODE,
    ("GET", "/api/budget-plan-versions/{version_id}/export.xlsx"): _BUDGET_NODE,
    ("GET", "/api/budget-plan-versions/{version_id}/export.pdf"): _BUDGET_NODE,
    ("GET", "/api/budgets"): "budget.tree_router._has_full_view + member teams",
    ("GET", "/api/budget-years"): "budget.tree_router._has_full_view + member teams",
    ("GET", "/api/budgets/{budget_id}/applications"): _BUDGET_NODE,
    ("GET", "/api/budgets/{budget_id}/expenses"): _BUDGET_NODE,
    ("GET", "/api/budgets/{budget_id}/fiscal-years"): _BUDGET_NODE,
    ("GET", "/api/budgets/{budget_id}/fiscal-years/{fiscal_year_id}/plan"): _BUDGET_NODE,
    ("GET", "/api/budgets/{budget_id}/plan-steps"): _BUDGET_NODE,
    ("GET", "/api/calendar/entries"): (
        "CalendarEntries.between (meeting_read_scope, BoardAccess.scope, appointments.readable)"
    ),
    ("GET", "/api/calendar/search"): (
        "CalendarEntries.search (meeting_read_scope, BoardAccess.scope, appointments.readable)"
    ),
    ("GET", "/api/calendar/people"): "master data: id and name, AppointmentService.people_search",
    ("POST", "/api/calendar/appointments"): (
        "AppointmentService.create (own Termin; org.calendar.publish, rules.forbidden_teams)"
    ),
    ("GET", "/api/calendar/appointments/{appointment_id}"): _TERMIN_READ,
    ("PUT", "/api/calendar/appointments/{appointment_id}"): _TERMIN_EDIT,
    ("DELETE", "/api/calendar/appointments/{appointment_id}"): _TERMIN_EDIT,
    ("PUT", "/api/calendar/appointments/{appointment_id}/answer"): "calendar.rules.is_invited",
    ("GET", "/api/calendar/external/{entry_id}"): (
        "ExternalCalendarService.entry (MeetingRules.meeting_read_scope of the calendar)"
    ),
    ("GET", "/api/calendar/me"): _SELF,
    ("POST", "/api/calendar/me/rotate"): _SELF,
    ("GET", "/api/delegations"): "DelegationService.list (own delegations, _can_manage)",
    ("POST", "/api/delegations"): "DelegationService.create (_independently_eligible, lead)",
    ("DELETE", "/api/delegations/{delegation_id}"): (
        "DelegationService.revoke (delegator or live lead)"
    ),
    ("GET", "/api/delegations/meetings/{meeting_id}/context"): _DELEGATION_VIEW,
    ("GET", "/api/delegations/meetings/{meeting_id}/recipients"): _DELEGATION_VIEW,
    ("GET", "/api/delegations/substitutes"): _DELEGATION_VIEW,
    ("GET", "/api/delegations/votes/{vote_id}/status"): (
        "DelegationService.vote_status (own delegations only)"
    ),
    ("GET", "/api/teams/{team_id}/attendance"): _TEAM_VIEW,
    ("GET", "/api/teams/{team_id}/attendance/export.xlsx"): (
        "team_pages.tabs_router (team.meeting.run in the Team)"
    ),
    ("GET", "/api/teams/{team_id}/attendance/{principal_id}"): _TEAM_VIEW,
    ("GET", "/api/teams/{team_id}/decisions"): _TEAM_VIEW,
    ("POST", "/api/teams/{team_id}/notify"): (
        "require_team + notify.notify_members (policy.holds_team_permission team.member.notify)"
    ),
    ("GET", "/api/teams/{team_id}/logo"): "policy.can_view_team",
    ("GET", "/api/teams/{team_id}/meeting-defaults"): _MEETING_MANAGE,
    ("GET", "/api/teams/{team_id}/meeting-members"): _MEETING_MANAGE,
    ("GET", "/api/teams/{team_id}/meetings"): _TEAM_VIEW,
    ("GET", "/api/teams/{team_id}/members"): _TEAM_VIEW,
    ("GET", "/api/meetings"): "PermissionOps._visible_team_ids",
    ("POST", "/api/meetings"): _MEETING_MANAGE,
    ("GET", "/api/meetings/teams"): "PermissionOps._visible_team_ids",
    ("GET", "/api/meetings/timeline"): "PermissionOps._visible_team_ids",
    ("GET", "/api/meetings/{meeting_id}"): _LIVE,
    ("PATCH", "/api/meetings/{meeting_id}"): (
        "MeetingService.patch (can_manage, can_write, can_set_current_item, can_mark_done)"
    ),
    ("DELETE", "/api/meetings/{meeting_id}"): _MEETING_MANAGE,
    ("GET", "/api/meetings/{meeting_id}/agenda"): _LIVE,
    ("POST", "/api/meetings/{meeting_id}/agenda"): _MEETING_WRITE,
    ("GET", "/api/meetings/{meeting_id}/agenda/assignable"): _LIVE,
    ("GET", "/api/meetings/{meeting_id}/agenda/assignable-plans"): _LIVE,
    ("PUT", "/api/meetings/{meeting_id}/agenda/order"): _MEETING_WRITE,
    ("PATCH", "/api/meetings/{meeting_id}/agenda/{item_id}"): _MEETING_WRITE,
    ("DELETE", "/api/meetings/{meeting_id}/agenda/{item_id}"): _MEETING_WRITE,
    ("PUT", "/api/meetings/{meeting_id}/agenda/{item_id}/done"): _MEETING_WRITE,
    ("PUT", "/api/meetings/{meeting_id}/agenda/{item_id}/duration"): _MEETING_WRITE,
    ("GET", "/api/meetings/{meeting_id}/attendance"): _LIVE,
    ("PUT", "/api/meetings/{meeting_id}/attendance/me"): "AttendanceService.set_self (own row)",
    ("POST", "/api/meetings/{meeting_id}/attendance/me/late-excuse"): (
        "AttendanceService.excuse_late (own row)"
    ),
    ("PUT", "/api/meetings/{meeting_id}/attendance/{principal_id}"): (
        "livevote.router._require_lead (PermissionOps.can_write)"
    ),
    ("DELETE", "/api/meetings/{meeting_id}/attendance/{principal_id}"): (
        "livevote.router._require_lead (PermissionOps.can_write)"
    ),
    ("POST", "/api/meetings/{meeting_id}/documents"): "ProtocolService.authorize_text_meeting",
    ("POST", "/api/meetings/{meeting_id}/documents/paperless"): (
        "ProtocolService.authorize_text_meeting (org.integration.paperless.use in the route)"
    ),
    ("GET", "/api/meetings/{meeting_id}/guests"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/guests/admit-all"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/guests/{guest_id}/admit"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/guests/{guest_id}/reject"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/guests/{guest_id}/remove"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/guests/{guest_id}/rename"): _MEETING_MANAGE,
    ("GET", "/api/meetings/join/{code}"): _LIVE,
    ("GET", "/api/meetings/{meeting_id}/join-link"): _MEETING_MANAGE,
    ("POST", "/api/meetings/{meeting_id}/join-code/rotate"): _MEETING_MANAGE,
    ("GET", "/api/meetings/{meeting_id}/protocol"): "ProtocolService.authorize_read_meeting",
    ("POST", "/api/meetings/{meeting_id}/protocol"): "ProtocolService.authorize_write_meeting",
    ("GET", "/api/meetings/{meeting_id}/known-names"): "ProtocolService.authorize_text_meeting",
    ("POST", "/api/meetings/{meeting_id}/minute-taker-handover"): "HandoverOps.can_hand_over",
    ("DELETE", "/api/meetings/{meeting_id}/minute-taker-handover"): "HandoverOps.can_hand_over",
    ("POST", "/api/meetings/{meeting_id}/votes"): (
        f"{_MEETING_VOTES} + PermissionOps.assert_can_run_votes"
    ),
    ("POST", "/api/meetings/{meeting_id}/votes/{vote_id}/open"): (
        f"{_MEETING_VOTES} + PermissionOps.assert_can_run_votes"
    ),
    ("DELETE", "/api/meetings/{meeting_id}/votes/{vote_id}"): _MEETING_VOTES,
    ("PUT", "/api/meetings/{meeting_id}/votes/{vote_id}"): _MEETING_VOTES,
    ("GET", "/api/notifications/preferences"): _SELF,
    ("PUT", "/api/notifications/preferences"): _SELF,
    ("GET", "/api/push/key"): _SELF,
    ("GET", "/api/push/devices"): _SELF,
    ("POST", "/api/push/devices"): _SELF,
    ("DELETE", "/api/push/devices/{device_id}"): "PushService.remove (own device)",
    ("GET", "/api/push/preferences"): _SELF,
    ("PUT", "/api/push/preferences"): _SELF,
    ("GET", "/api/oauth/consent-request"): _SELF,
    (
        "POST",
        "/api/oauth/consent",
    ): "self: oauth_router.consent (org.integration.mcp.use after the deny path)",
    ("GET", "/api/oauth/finish"): _SELF,
    ("GET", "/api/nextcloud/accounts"): _SELF,
    ("POST", "/api/nextcloud/accounts/{cloud_key}/connect"): _SELF,
    ("GET", "/api/nextcloud/callback"): "self: accounts.read_state (state of the caller)",
    ("DELETE", "/api/nextcloud/accounts/{cloud_key}"): _SELF,
    ("GET", "/api/oauth/grants"): _SELF,
    ("DELETE", "/api/oauth/grants"): _SELF,
    ("DELETE", "/api/oauth/grants/{grant_id}"): "oauth_router.revoke_grant (own grant)",
    ("GET", "/api/principals/me/avatar"): _SELF,
    ("GET", "/api/principals/{principal_id}/avatar"): "master data: the Gravatar of a person",
    ("PATCH", "/api/protocols/{protocol_id}"): (
        "ProtocolService.authorize_write + ProtocolService.authorize_finalize"
    ),
    ("DELETE", "/api/protocols/{protocol_id}"): _PROTOCOL_WRITE,
    ("POST", "/api/protocols/{protocol_id}/finalize"): "ProtocolService.authorize_finalize",
    ("POST", "/api/protocols/{protocol_id}/draft-mail"): "ProtocolService.authorize_write",
    ("GET", "/api/protocols/{protocol_id}/draft-pdf"): _PROTOCOL_READ,
    ("PUT", "/api/protocols/{protocol_id}/approval"): "ProtocolService.authorize_finalize",
    ("DELETE", "/api/protocols/{protocol_id}/approval"): "ProtocolService.authorize_finalize",
    ("POST", "/api/protocols/{protocol_id}/reopen"): "ProtocolService.authorize_finalize",
    ("POST", "/api/protocols/{protocol_id}/send"): "ProtocolService.authorize_finalize",
    ("GET", "/api/protocols/{protocol_id}/pdf"): _PROTOCOL_READ,
    ("GET", "/api/protocols/{protocol_id}/pdf/public"): _PROTOCOL_READ,
    ("POST", "/api/protocols/{protocol_id}/votes"): _PROTOCOL_WRITE,
    ("GET", "/api/permissions"): "the catalogue of keys and scopes, the same for every session",
    ("GET", "/api/roles"): "RoleService.list_roles (team.view in the team, spec 003543)",
    ("POST", "/api/teams/{team_id}/roles"): _ROLE_EDIT,
    ("GET", "/api/roles/{role_id}"): "RoleService.get_role (team.view in the team)",
    ("PATCH", "/api/roles/{role_id}"): _ROLE_EDIT,
    ("DELETE", "/api/roles/{role_id}"): _ROLE_EDIT,
    ("GET", "/api/roles/{role_id}/holders"): "RoleService.holders_of (team.view in the team)",
    ("GET", "/api/roles/{role_id}/memberships"): "RoleService.memberships_of (team.view)",
    ("POST", "/api/roles/{role_id}/memberships"): _ROLE_ASSIGN,
    ("PATCH", "/api/memberships/{membership_id}"): _ROLE_ASSIGN,
    ("DELETE", "/api/memberships/{membership_id}"): _ROLE_ASSIGN,
    (
        "PUT",
        "/api/memberships/{membership_id}/represents",
    ): "RoleService.set_represents (org.admin.office.assign)",
    ("GET", "/api/teams"): "TeamService.listing (the teams that the caller reads, 003574)",
    ("POST", "/api/teams"): _TEAM_ADMIN,
    ("GET", "/api/teams/{team_id}"): _TEAM_READ,
    ("PATCH", "/api/teams/{team_id}"): _TEAM_ADMIN,
    (
        "DELETE",
        "/api/teams/{team_id}",
    ): "TeamService.delete (org.admin.team.manage, 409 with history)",
    ("POST", "/api/teams/{team_id}/archive"): "TeamService.archive (org.admin.team.manage, 003567)",
    (
        "DELETE",
        "/api/teams/{team_id}/archive",
    ): "TeamService.unarchive (org.admin.team.manage, 003567)",
    ("GET", "/api/teams/{team_id}/info"): _TEAM_READ,
    ("PUT", "/api/teams/{team_id}/info"): (
        "TeamInfoService.save_info (policy.has_team_permission team.info.edit, 001011)"
    ),
    ("GET", "/api/teams/{team_id}/meeting-settings"): _TEAM_READ,
    ("GET", "/api/todos/all/boards"): _TODO_SCOPE,
    ("GET", "/api/todos/boards"): _TODO_SCOPE,
    ("GET", "/api/todos/boards/{board_id}"): _TODO_READ,
    ("PATCH", "/api/todos/boards/{board_id}"): _TODO_CONFIGURE,
    ("GET", "/api/todos/boards/{board_id}/archive"): _TODO_READ,
    ("POST", "/api/todos/boards/{board_id}/columns"): _TODO_CONFIGURE,
    ("PUT", "/api/todos/boards/{board_id}/columns/order"): _TODO_CONFIGURE,
    ("PATCH", "/api/todos/boards/{board_id}/columns/{column_id}"): _TODO_CONFIGURE,
    ("DELETE", "/api/todos/boards/{board_id}/columns/{column_id}"): _TODO_CONFIGURE,
    ("POST", "/api/todos/boards/{board_id}/labels"): _TODO_CONFIGURE,
    ("PATCH", "/api/todos/boards/{board_id}/labels/{label_id}"): _TODO_CONFIGURE,
    ("DELETE", "/api/todos/boards/{board_id}/labels/{label_id}"): _TODO_CONFIGURE,
    ("GET", "/api/todos/boards/{board_id}/members"): _TODO_READ,
    ("GET", "/api/todos/cards"): _TODO_READ,
    ("POST", "/api/todos/cards"): _TODO_WRITE,
    ("GET", "/api/todos/cards/{card_id}"): _TODO_READ,
    ("PATCH", "/api/todos/cards/{card_id}"): _TODO_WRITE,
    ("DELETE", "/api/todos/cards/{card_id}"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/assignees"): _TODO_WRITE,
    ("DELETE", "/api/todos/cards/{card_id}/assignees/{principal_id}"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/checklist"): _TODO_WRITE,
    ("PATCH", "/api/todos/cards/{card_id}/checklist/{item_id}"): _TODO_WRITE,
    ("DELETE", "/api/todos/cards/{card_id}/checklist/{item_id}"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/comments"): _TODO_WRITE,
    ("PATCH", "/api/todos/cards/{card_id}/comments/{comment_id}"): _TODO_WRITE,
    ("DELETE", "/api/todos/cards/{card_id}/comments/{comment_id}"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/labels"): _TODO_WRITE,
    ("DELETE", "/api/todos/cards/{card_id}/labels/{label_id}"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/move"): _TODO_WRITE,
    ("POST", "/api/todos/cards/{card_id}/restore"): _TODO_WRITE,
    ("GET", "/api/todos/cards/{card_id}/tile"): _TODO_READ,
    ("POST", "/api/todos/cards/{card_id}/transfer"): _TODO_WRITE,
    ("GET", "/api/todos/entry-options"): "master data: teams and person names for the picker",
    ("GET", "/api/links"): "LinkService.of (LinkResolver.readable per kind, spec 001407)",
    ("POST", "/api/links"): "LinkService.add (LinkRights.can_change, spec 001404)",
    ("DELETE", "/api/links/{link_id}"): "LinkService.remove (LinkRights.can_change, spec 001404)",
    ("GET", "/api/links/targets"): "todos.access.token_reads + LinkResolver.search",
    ("GET", "/api/links/{link_id}/view"): "BoardAccess.can_read + LinkResolver grant (spec 000487)",
    ("GET", "/api/todos/mine"): _TODO_SCOPE,
    ("GET", "/api/todos/mine/boards"): _TODO_SCOPE,
    ("GET", "/api/events"): _EVENT_TEAM,
    ("POST", "/api/events"): _EVENT_TEAM,
    ("GET", "/api/events/teams"): _EVENT_TEAM,
    ("GET", "/api/events/refs"): _EVENT_TEAM,
    ("GET", "/api/events/{event_id}/sales"): _EVENT_TEAM,
    ("POST", "/api/events/{event_id}/sales/refresh"): _EVENT_TEAM,
    ("GET", "/api/sales-sync"): "self: tells which integrations are on, no object (spec 003104)",
    ("POST", "/api/sales-sync"): (
        "event_sales.router.run_sync (org.finance.booking.manage for the page bookings, a team "
        "of an Event for the page events, spec 003104)"
    ),
    ("GET", "/api/events/series"): "any member; names of series only (spec 000483)",
    ("POST", "/api/events/series"): "EventService.create_series (member of a team, spec 000483)",
    ("GET", "/api/events/{event_id}"): _EVENT_TEAM,
    ("PATCH", "/api/events/{event_id}"): _EVENT_TEAM,
    ("DELETE", "/api/events/{event_id}"): _EVENT_TEAM,
    ("POST", "/api/events/{event_id}/status"): _EVENT_TEAM,
    ("GET", "/api/votes"): "voting.listing.read_scope",
    ("POST", "/api/votes"): (
        "PollService.can_create (policy.has_team_permission team.vote.run), also for "
        "CircularService.create"
    ),
    ("GET", "/api/votes/circular-rules"): "master data: circularMinDays for the create form",
    ("GET", "/api/votes/{vote_id}"): "VotingService.assert_can_read",
    ("PATCH", "/api/votes/{vote_id}"): _MANAGE_VOTE,
    ("DELETE", "/api/votes/{vote_id}"): _MANAGE_VOTE,
    ("POST", "/api/votes/{vote_id}/ballot"): "VotingService.cast (roster of the vote)",
    ("POST", "/api/votes/{vote_id}/cancel"): _RUN_VOTE,
    ("POST", "/api/votes/{vote_id}/close"): _RUN_VOTE,
    ("POST", "/api/votes/{vote_id}/draw-lot"): _MANAGE_VOTE,
    ("POST", "/api/votes/{vote_id}/next-round"): _MANAGE_VOTE,
    ("POST", "/api/votes/{vote_id}/objection"): (
        "CircularService.object (VotingService.can_cast_own: roster of the vote)"
    ),
    ("POST", "/api/votes/{vote_id}/open"): _RUN_VOTE,
    ("GET", "/api/admin/staff/free-days"): _STAFF_SETUP,
    ("POST", "/api/admin/staff/free-days"): _STAFF_SETUP,
    ("DELETE", "/api/admin/staff/free-days/{day_id}"): _STAFF_SETUP,
    ("PUT", "/api/admin/staff/free-days/{day_id}"): _STAFF_SETUP,
    ("GET", "/api/admin/staff/kinds"): _STAFF_SETUP,
    ("POST", "/api/admin/staff/kinds"): _STAFF_SETUP,
    ("DELETE", "/api/admin/staff/kinds/{kind_id}"): _STAFF_SETUP,
    ("PUT", "/api/admin/staff/kinds/{kind_id}"): _STAFF_SETUP,
    ("GET", "/api/admin/staff/settings"): _STAFF_SETUP,
    ("PUT", "/api/admin/staff/settings"): _STAFF_SETUP,
    ("DELETE", "/api/documents/{document_id}"): _DOCUMENT_MANAGE,
    ("PATCH", "/api/documents/{document_id}"): _DOCUMENT_MANAGE,
    ("POST", "/api/documents/{document_id}/versions/{number}/restore"): _DOCUMENT_MANAGE,
    ("GET", "/api/staff/absences/{absence_id}"): _STAFF,
    ("PATCH", "/api/staff/absences/{absence_id}"): _STAFF_MANAGE,
    ("POST", "/api/staff/absences/{absence_id}/approve"): _STAFF_DECIDE,
    ("POST", "/api/staff/absences/{absence_id}/cancel"): _STAFF,
    ("POST", "/api/staff/absences/{absence_id}/delete"): _STAFF_MANAGE,
    ("POST", "/api/staff/absences/{absence_id}/reject"): _STAFF_DECIDE,
    ("POST", "/api/staff/absences/{absence_id}/withdraw"): _STAFF,
    ("GET", "/api/staff/absent"): _STAFF,
    ("GET", "/api/staff/approvals"): _STAFF_DECIDE,
    ("POST", "/api/staff/clock/in"): _SELF,
    ("POST", "/api/staff/clock/out"): _SELF,
    ("GET", "/api/staff/employments"): _STAFF_MANAGE,
    ("POST", "/api/staff/employments"): _STAFF_MANAGE,
    ("DELETE", "/api/staff/employments/{employment_id}"): _STAFF_MANAGE,
    ("GET", "/api/staff/employments/{employment_id}"): _STAFF,
    ("PATCH", "/api/staff/employments/{employment_id}"): _STAFF_MANAGE,
    ("GET", "/api/staff/employments/{employment_id}/absences"): _STAFF,
    ("POST", "/api/staff/employments/{employment_id}/absences"): _STAFF,
    ("POST", "/api/staff/employments/{employment_id}/absences/preview"): _STAFF,
    ("POST", "/api/staff/employments/{employment_id}/corrections"): _STAFF_MANAGE,
    ("PUT", "/api/staff/employments/{employment_id}/entitlements/{year}"): _STAFF_MANAGE,
    ("POST", "/api/staff/employments/{employment_id}/entries"): _STAFF,
    ("GET", "/api/staff/employments/{employment_id}/export/{year}.xlsx"): _STAFF,
    ("GET", "/api/staff/employments/{employment_id}/months"): _STAFF,
    ("GET", "/api/staff/employments/{employment_id}/months/{year}/{month}"): _STAFF,
    ("POST", "/api/staff/employments/{employment_id}/months/{year}/{month}/close"): _STAFF,
    ("POST", "/api/staff/employments/{employment_id}/months/{year}/{month}/return"): _STAFF_DECIDE,
    (
        "POST",
        "/api/staff/employments/{employment_id}/months/{year}/{month}/sign-off",
    ): _STAFF_DECIDE,
    ("PUT", "/api/staff/employments/{employment_id}/start-values"): _STAFF_MANAGE,
    ("DELETE", "/api/staff/employments/{employment_id}/start-values/{start_id}"): _STAFF_MANAGE,
    ("PUT", "/api/staff/employments/{employment_id}/value-sets"): _STAFF_MANAGE,
    ("DELETE", "/api/staff/employments/{employment_id}/value-sets/{value_set_id}"): _STAFF_MANAGE,
    ("PATCH", "/api/staff/entries/{entry_id}"): _STAFF,
    ("POST", "/api/staff/entries/{entry_id}/delete"): _STAFF,
    ("GET", "/api/staff/hints"): _STAFF,
    ("GET", "/api/staff/kinds"): _STAFF,
    ("GET", "/api/staff/me"): _STAFF,
    ("GET", "/api/staff/people"): _STAFF_MANAGE,
    ("WS", "/api/ws/meetings/{meeting_id}"): "livevote.router._authorize (is_participant)",
    ("WS", "/api/ws/meetings/{meeting_id}/projector"): (
        "livevote.router._authorize (is_participant)"
    ),
    ("WS", "/api/ws/todos"): "TodoLiveConnection (BoardAccess.can_read per board)",
}

_PERMISSION_FACTORIES: Final[tuple[Callable[..., Any], ...]] = (
    require_principal,
    require_any_permission,
)
_NAMED_FACTORIES: Final[tuple[Callable[..., Any], ...]] = (require_group, require_applicant)


def _closure_of(call: Callable[..., Any], factories: tuple[Callable[..., Any], ...]) -> bool:
    qualname = getattr(call, "__qualname__", "")
    return any(qualname.startswith(f"{f.__qualname__}.<locals>.") for f in factories)


def _names_permission(call: Callable[..., Any]) -> bool:
    """Tell if an auth closure names a permission, a group or the applicant scope."""
    if _closure_of(call, _NAMED_FACTORIES):
        return True
    if _closure_of(call, _PERMISSION_FACTORIES):
        return bool(inspect.getclosurevars(call).nonlocals.get("perms"))
    return False


def _unnamed() -> set[tuple[str, str]]:
    """Return the authenticated routes whose gate names no permission."""
    out: set[tuple[str, str]] = set()
    for method, path, calls in _routes():
        gates = [call for call in calls if _is_auth(call)]
        if gates and not any(_names_permission(call) for call in gates):
            out.add((method, path))
    return out


def test_every_route_without_a_named_permission_is_listed() -> None:
    unnamed = _unnamed()
    listed = set(OBJECT_CHECK_ROUTES)
    assert sorted(unnamed - listed) == [], "a route has a bare gate and is not listed"
    assert sorted(listed - unnamed) == [], "a list entry is gone or now names a permission"


def test_every_entry_names_its_policy() -> None:
    assert all(rule.strip() for rule in OBJECT_CHECK_ROUTES.values())


def test_names_permission_reads_the_closure() -> None:
    assert _names_permission(require_principal("x"))
    assert not _names_permission(require_principal())
    assert _names_permission(require_any_permission("x", "y"))
    assert not _names_permission(require_any_permission())
    assert _names_permission(require_group("g"))
    assert _names_permission(require_applicant())
    assert not _names_permission(_unnamed)
