---
id: "003533"
title: A new team starts with board and info
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A new team starts with board and info

A new team must have the features `board` and `info` on and each other feature off.

Reason: A working group needs a board and a place for its purpose at once. Meetings change the right to vote, so a person switches them on with intent (spec 003569).

Test: An integration test makes a team and reads `board` and `info` as on and `meetings`, `substitutes` and `calendar` as off.
