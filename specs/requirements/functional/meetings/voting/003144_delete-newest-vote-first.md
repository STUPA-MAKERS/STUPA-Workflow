---
id: "003144"
title: A vote with a repeat or a next Wahlgang is deleted after it
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - backend/app/modules/voting
  - frontend/src/app/features/meetings
---

# A vote with a repeat or a next Wahlgang is deleted after it

A vote that has a repeat or a next Wahlgang that is not cancelled must answer 409
`vote_has_successor` to a delete. The person deletes the newest vote of the line first.

Reason: A delete that takes the whole line along removes several decisions without notice.
From the newest back, each delete stays visible and each step of 003141 stays correct.
