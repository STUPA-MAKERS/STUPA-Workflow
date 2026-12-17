---
id: "003550"
title: Two memberships of one person in one role do not overlap
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
---

# Two memberships of one person in one role do not overlap

The same person must not have two memberships of one role with terms that share a day. A request that makes such an overlap must get 409 `membership_overlap`.

Reason: Two rows for one day give two answers to the question who gave the role and when it ends.

Test: An integration test adds a second membership of the same person and role with a term that shares one day with the first one and gets 409. A term that starts on the day after the end of the first one gets 201.
