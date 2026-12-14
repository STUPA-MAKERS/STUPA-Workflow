---
id: "003505"
title: A manual role can have a holder limit
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/roles
---

# A manual role can have a holder limit

A role with the source `manual` can have a holder limit, a whole number of 1 or more. A role without a limit has no limit on the number of holders. On no day must more assignments of the role be valid than the limit. An assignment that breaks the limit on one day of its term must get 409, also when only a future part of its term breaks it. A limit that is lower than the number of assignments on one day from today on must get 409. A change of the limit must go into the audit log.

Reason: Many roles of this kind have a fixed number of seats. A successor can get the role in advance for the day after the end of the term before.

Test: An integration test sets the limit 1. A second assignment with the same term gets 409. An assignment that starts on the day after the end of the first one gets 201.
