---
id: "001851"
title: Only team.member.notify sends a message to the members
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
tests:
  - "backend/tests/integration/modules/team_pages/test_team_notify.py:test_only_members_notify_sends"
implementation:
  - backend/app/modules/teams/holders.py
  - backend/app/modules/team_pages/notify.py
  - backend/app/modules/auth/oauth.py
  - backend/migrations/versions/c4e8a1f07b52_members_notify.py
  - frontend/src/app/pages/admin/admin.models.ts
scope:
  - backend/app/modules/teams
  - backend/app/modules/team_pages
  - backend/app/modules/auth
  - frontend/src/app/features/teams
  - frontend/src/app/pages/admin
---

# Only team.member.notify sends a message to the members

Only a holder of `team.member.notify` in a team must be able to send a message to the members of that team (spec 001852). The permission must come from a role of the team itself (spec 003706). `team.member.notify` in a role of the root team must not give the send in a different team; this is an exception to the scope rule (spec 003538). The OAuth scope `teams:write` must cap it (spec 003590). The role editor must show it as "Mitglieder benachrichtigen".

Reason: A mail to all members is a message in the name of the team. A separate permission lets a team give the right to other roles, for example a Schriftführung. A person outside the team must not write in its name, so a role of the organisation does not give the send.

Test: A backend test that a holder of `team.member.notify` sends, a member without it gets 403 a person with only the role `admin` gets 403, and a person with `team.member.notify` only from a role of the root team gets 403.
