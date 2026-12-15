---
id: "003505"
title: A manual role can have a holder limit
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/roles
---

# A manual role can have a holder limit

A role with the source `manual` can have a holder limit, a whole number of 1 or more. A role without a limit has no limit on the number of holders. On no day must more memberships of the role be valid than the limit. The limit must count each membership, also the membership of an account that is not active. A membership that breaks the limit on one day of its term must get 409 `holder_limit_exceeded`, also when only a future part of its term breaks it. A limit that is lower than the number of memberships on one day from today on must get 409. A change of the limit must go into the audit log.

Reason: Many roles of this kind have a fixed number of seats. A successor can get the role in advance for the day after the end of the term before. A seat stays taken until a person ends the membership, so a deactivated account does not free it without a decision.

Test: An integration test sets the limit 1. A second membership with the same term gets 409. A membership that starts on the day after the end of the first one gets 201.
