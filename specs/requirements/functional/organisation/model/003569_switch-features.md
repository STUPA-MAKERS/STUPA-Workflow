---
id: "003569"
title: Only admin.teams switches meetings and substitutes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Only admin.teams switches meetings and substitutes

A person with `team.manage` in a team must be able to switch `board`, `info` and `calendar` of this team. Only a person with `admin.teams` must be able to switch `meetings` and `substitutes` (403). Each switch of a feature must go into the audit log.

Reason: Meetings and substitutes change the right to vote, so they stay with the admins. A working group can still organise itself.

Test: An integration test switches `calendar` with `team.manage` and gets 200. It switches `meetings` with `team.manage` and gets 403, and with `admin.teams` gets 200.
