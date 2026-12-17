---
id: "000028"
title: Only the protokollant opens and closes a meeting vote
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/voting/service
  - backend/app/modules/voting/router.py
scope:
  - backend/app/modules/voting
  - frontend/src/app/features/voting
---

# Only the protokollant opens and closes a meeting vote

Only the protokollant must be able to open and close a vote in a meeting. A holder of `team.meeting.run` or `team.vote.run` in the team and the protokollant must be able to prepare, cancel and delete a vote.
