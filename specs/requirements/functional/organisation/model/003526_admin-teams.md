---
id: "003526"
title: admin.teams manages the teams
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

# admin.teams manages the teams

The permission `admin.teams` must replace `admin.gremien`. A person with `admin.teams` must be able to make, change and delete each team, to set its parent, to switch each feature and to change the meeting settings. A person with `team.create` must be able to make a team with `board`, `info` and `calendar` only, and becomes its first holder of a role with `team.manage`. A person with `team.manage` in a team must be able to switch `board`, `info` and `calendar` of this team. Only `admin.teams` must switch `meetings` and `substitutes` (403). The delete of a team must get 409 while a role of the team has a membership, also an ended one, or while the team has a child team.

Reason: Meetings and substitutes change the right to vote, so they stay with the admins. A working group can still organise itself.

Test: An integration test switches `meetings` with `team.manage` and gets 403, and with `admin.teams` gets 200. The delete of a team with an ended membership gets 409.
