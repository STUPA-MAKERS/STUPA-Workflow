---
id: "003571"
title: The entry Teams shows for each signed-in account
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003076"
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/layout/nav.service.ts
  - frontend/src/app/app.routes.ts
  - backend/app/modules/account
---

# The entry Teams shows for each signed-in account

The navigation must show the entry "Teams", and the route `/teams` must open, for each signed-in account. The list must hold the teams that the person may read (spec 003574), so it holds at least the root team. `GET /api/auth/me` must have no field `in_any_team`.

Reason: Each active account reads the root team (spec 003540), so each account has a team to open. A rule for who sees the entry is no more necessary.

Test: A frontend unit test shows the entry for an account without a membership. The list of this account holds only the root team.
