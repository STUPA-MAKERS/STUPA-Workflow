---
id: "003621"
title: "A locked month changes only with a reason"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A locked month changes only with a reason

Only a holder of `staff.manage` must be able to change an entry or an absence of a signed-off month. The change must need a reason of 1 to 500 characters. The change must make a new version of the month record (spec 003309) and keep the old version.

Reason: The month record is a proof. A later change must stay traceable.

Test: A backend unit test changes an entry of a signed-off month without a reason and gets 422, with a reason it finds a second version of the record.
