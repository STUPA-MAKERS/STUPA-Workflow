---
id: "003538"
title: A permission of the scope team acts only in the team of its role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
replaces:
  - "000267"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A permission of the scope team acts only in the team of its role

A role of the root team can hold permissions of both scopes, except the two of spec 003578. A role of a different team must hold only permissions of the scope `team` (422 `permission_scope`). A permission of the scope `team` in a role of a team other than the root team must act only in the team of the role. A permission of the scope `team` in a role of the root team must act in each team. The two exceptions are `team.role.manage` on the roles of the root team (spec 003546) and `team.member.notify` (spec 001851). This is the only way to a right in all teams (spec 003575). A raw OIDC claim must give no permission.

Reason: A right in a team comes from a role of that team, or from a role of the organisation that an admin gave it to with intent. No other way gives a right in a team.

Test: An integration test gets 422 for a permission of the scope `organisation` on a role of a team other than the root team. A person with `team.board.edit` from a role of team A does not have it in team B. A person with `team.meeting.run` from a role of the root team has it in team A and in team B.
