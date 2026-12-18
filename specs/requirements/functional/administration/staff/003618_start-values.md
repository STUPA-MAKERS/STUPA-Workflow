---
id: "003618"
title: "An employment has start values"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An employment has start values

A holder of `org.staff.manage` must be able to set start values for an employment: a date, the time credit in hours and minutes and the remaining vacation in days. The sums (spec 003607, 003616) must start from the latest start values on or before a day. Start values must not have a date in a closed or signed-off month (409).

Reason: An organisation that starts with the feature has balances from before. They come into the platform once.

Test: A backend unit test sets 12 hours of time credit at 1 January and finds 12 hours plus the differences of January at its end.
