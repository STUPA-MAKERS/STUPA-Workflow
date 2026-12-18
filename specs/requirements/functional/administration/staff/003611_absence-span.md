---
id: "003611"
title: "An absence has a span and half days"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An absence has a span and half days

An absence must have a kind, a first day, a last day and an optional remark of at most 500 characters. The first day and the last day must each have a mark for a half day. Two absences of one employee must not overlap, except as in (spec 003615). The platform must count the work days of the span: each day with a SOLL above 0 (spec 003604, 003608). A half day must count 0.5 days for `vacation` and must raise the IST by half the SOLL. For `ist_equals_soll`, a half day must raise the IST of the day by half the SOLL. For `time_off`, a half day has no effect of its own: the time entries of the day decide its difference.

Reason: The platform counts the days, so nobody counts weekends or free days by hand.

Test: A backend unit test makes an absence with the effect `vacation` from a Thursday with half a day to the next Tuesday and counts 3.5 days, with no free day in the span and a SOLL of 0 on the weekend.
