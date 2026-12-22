---
id: "003621"
title: "A closed or signed-off month changes only with a reason"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A closed or signed-off month changes only with a reason

Only a holder of `org.staff.manage` must be able to change a time entry or an absence of a closed or signed-off month, and only for a different person (spec 003603). The change must need a reason of 1 to 500 characters. A change of a signed-off month must make a new version of the month record (spec 003309, 003624) that names the correction with its reason, and must keep the old version. The state of the month must stay.

Reason: The month record is a proof. A later change must stay traceable.

Test: A backend unit test changes an entry of a signed-off month without a reason and gets 422. With a reason it finds a second version of the record.
