---
id: "003146"
title: The delete of a vote asks with its question and result
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "frontend/src/app/features/voting/delete-vote-dialog/delete-vote-dialog.component.spec.ts:DeleteVoteDialogComponent"
implementation:
  - frontend/src/app/features/voting/delete-vote-dialog/delete-vote-dialog.component.ts
  - frontend/src/app/features/meetings/meetings.component.ts
scope:
  - frontend/src/app/features/voting
  - frontend/src/app/features/meetings
---

# The delete of a vote asks with its question and result

Before the delete of a vote, the UI must show a dialog that names the question of the vote
and, for a closed vote, its result. The dialog must say that the delete cannot be undone.

Reason: The delete removes a decision of the Gremium for good, so the person must see which
decision goes.
