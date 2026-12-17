---
id: "003569"
title: Only admin.teams switches the features of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Only admin.teams switches the features of a team

Only a person with `admin.teams` must be able to switch a feature of a team: `meetings`, `substitutes`, `board`, `info` and `calendar`. Each other person must get 403. Each switch of a feature must go into the audit log.

Reason: Meetings and substitutes change the right to vote, so they stay with the admins. The owner decided on 2026-12-16 that each other setting of a team is also only in the Verwaltung (spec 003598), so one permission switches each feature.

Test: An integration test switches `calendar` and `meetings` with `admin.teams` and gets 200 each time. A person with `team.roles` in the team gets 403 for each of the two.
