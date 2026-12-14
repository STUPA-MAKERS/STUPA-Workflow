---
id: "003618"
title: "An employment has start values"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An employment has start values

A holder of `staff.manage` must be able to set start values for an employment: a date, the time credit in hours and minutes and the remaining vacation in days. The sums (spec 003607, 003616) must start from the latest start values on or before a day.

Reason: The balances of the old Excel files move into the platform once.

Test: A backend unit test sets 12 hours of time credit at 1 January and finds 12 hours plus the differences of January at its end.
