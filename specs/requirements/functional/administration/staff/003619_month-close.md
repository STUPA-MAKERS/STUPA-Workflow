---
id: "003619"
title: "The employee closes a month"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The employee closes a month

Each month of an employment must have one of the states `open`, `closed` and `signed_off`. The employee must be able to close an own open month after its last day. A holder of `org.staff.manage` must be able to close the month of a different person. A month with an open request for one of its days must not be closed (409). After the close, the employee must not change the time entries and absences of the month (409). An entry that the worker ended (spec 003606) must not block the close.

Reason: The close is the statement of the employee that the month is complete.

Test: A backend unit test closes a month with an open request and gets 409. After the close, a change of an entry by the employee gets 409. A close before the end of the month gets 409.
