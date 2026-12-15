---
id: "001851"
title: Only members.notify sends a message to the members
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/gremien/test_gremium_notify.py:test_only_members_notify_sends"
implementation:
  - backend/app/modules/gremien/gremium_roles.py
  - backend/app/modules/gremien_overview/notify.py
  - backend/app/modules/auth/oauth.py
  - backend/migrations/versions/c4e8a1f07b52_members_notify.py
  - frontend/src/app/pages/admin/admin.models.ts
scope:
  - backend/app/modules/gremien
  - backend/app/modules/gremien_overview
  - backend/app/modules/auth
  - frontend/src/app/features/gremien
  - frontend/src/app/pages/admin
---

# Only members.notify sends a message to the members

Only a holder of `members.notify` in a team must be able to send a message to the members of that team (spec 001852). The permission must come from the holder query (spec 003522), so the scope rule applies (spec 003538). The OAuth scope `committees:write` must cap it. The role editor must show it as "Mitglieder benachrichtigen".

Reason: A mail to all members is a message in the name of the team. A separate permission lets a team give the right to other roles, for example a Schriftführung.

Test: A backend test that a holder of `members.notify` sends, a member without it gets 403 and a person with only the role `admin` gets 403.
