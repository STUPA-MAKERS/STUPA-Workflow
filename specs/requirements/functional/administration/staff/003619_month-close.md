---
id: "003619"
title: "The employee closes a month"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The employee closes a month

Each month of an employment must have the states "offen", "abgeschlossen", "abgezeichnet". The employee must be able to close an open month after its last day. A holder of `staff.manage` must be able to close it too. A month with an open entry (spec 003606) or an open request in it must not be closed (409). After the close, the employee must not change the entries and absences of the month.

Reason: The close is the statement of the employee that the month is complete.

Test: A backend unit test closes a month with an open entry and gets 409. After the close, a change of an entry gets 409.
