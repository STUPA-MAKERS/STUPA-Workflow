---
id: "003141"
title: The delete of a closed vote moves its application back into the vote state
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - backend/app/modules/voting
  - backend/app/modules/livevote
  - backend/app/modules/flow
  - backend/app/modules/applications
---

# The delete of a closed vote moves its application back into the vote state

When a deleted closed vote fired the branch of its application, and the application still
sits in the state that this branch entered, the delete must move the application back into
the vote state from which the branch left. The decision of the vote (approved amount,
conditions) must give way to the decision before it. The timeline must show this step with
the note `vote:deleted`. The move back and the delete must commit together.

An application that left that state by another way must keep its state, and the delete must
still go ahead.

Reason: Without the vote the application has no decision of the Gremium. In the vote state the
Gremium can vote on it again at once, without a manual status change.
