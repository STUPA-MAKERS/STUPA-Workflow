---
id: "003144"
title: A vote with a repeat or a next Wahlgang is deleted after it
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "backend/tests/integration/modules/livevote/test_meeting_vote_delete_rules.py:test_a_repeat_keeps_the_vote_it_repeats"
implementation:
  - backend/app/modules/voting/held_delete.py
  - frontend/vendor/ui-kit/views/voting/src/vote-card-view.component.ts
scope:
  - backend/app/modules/voting
  - frontend/src/app/features/meetings
---

# A vote with a repeat or a next Wahlgang is deleted after it

A vote that has a repeat or a next Wahlgang that is not cancelled must answer 409 `vote_has_successor` to a delete. The person deletes the newest vote of the line first.

Reason: A delete that takes the whole line along removes several decisions without notice.
From the newest back, each delete stays visible and each step of (spec 003141) stays correct.
