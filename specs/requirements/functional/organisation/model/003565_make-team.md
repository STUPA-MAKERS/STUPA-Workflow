---
id: "003565"
title: team.create makes a team and team.manage makes a child team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003065"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# team.create makes a team and team.manage makes a child team

A person with `team.create` must be able to make a team without a parent. A person with `team.manage` in a team must be able to make a child team of this team. A person with `admin.teams` must be able to make a team in each place. A team that a person makes without `admin.teams` must have `meetings` and `substitutes` off.

Reason: The admins must not be the bottleneck for each working group, and a team organises its own child teams. Meetings change the right to vote, so they stay with the admins (spec 003569).

Test: An integration test makes a team with `team.create` and a child team with `team.manage` in the parent. A person with neither gets 403. A request of such a person with `meetings` on gets 403.
