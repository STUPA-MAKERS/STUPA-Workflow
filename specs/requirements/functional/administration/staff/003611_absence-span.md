---
id: "003611"
title: "An absence has a span and half days"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An absence has a span and half days

An absence must have a kind, a first day, a last day and an optional remark. The first day and the last day must each have the mark "halber Tag". The platform must count the work days of the span: each day with a SOLL above 0 (spec 003604, 003608). A half day must count 0.5 days for `vacation` and half the SOLL for `time_off`. For `ist_equals_soll`, a half day must raise the IST of the day to its SOLL.

Reason: The old form asks for the span and the number of free days. The platform counts them, so nobody counts weekends or holidays by hand.

Test: A backend unit test makes Urlaub from a Thursday with half a day to the next Tuesday and counts 3.5 days with a holiday-free week and a SOLL of 0 on the weekend.
