---
id: "001850"
title: A team notifies its members
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/team_pages/test_team_notify.py:test_manager_notifies_every_active_member"
  - "frontend/src/app/features/teams/team-detail/team-detail.component.spec.ts:TeamDetailComponent"
implementation:
  - backend/app/modules/team_pages/notify.py
  - backend/app/modules/team_pages/router.py
  - frontend/src/app/features/teams/team-detail/team-detail.component.ts
  - frontend/src/app/features/teams/team-notify-dialog/team-notify-dialog.component.ts
  - mcp/antragsplattform_mcp/tools/teams.py
scope:
  - backend/app/modules/teams
  - backend/app/modules/team_pages
  - frontend/src/app/features/teams
---

# A team notifies its members

The detail page of a team must show the action "Mitglieder benachrichtigen" to a holder of `team.member.notify` in that team, and to nobody else. The action must open a dialog with a subject and a message. A send must deliver one mail to each recipient of (spec 001852).

Reason: The managers of a team need one way to reach all members without a mailing list outside the platform.

Test: A frontend test that the action shows only with `team.member.notify`, and a backend test that a send delivers one mail to each member.
