---
id: "003628"
title: "Old data is deleted after a time limit"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Old data is deleted after a time limit

The worker must delete the time entries, the absences, the requests, the months and their documents of a calendar year when the time limit after the end of the year is over. The time limit must be 2 years until a holder of `staff.manage` changes it in the settings of the feature. Before the delete, the worker must store the balances at the end of the deleted year as start values (spec 003618).

Reason: § 16 ArbZG and § 17 MiLoG ask for 2 years. Old data must not stay longer than needed.

Test: A backend unit test runs the worker in 2029 and finds no entry of 2026, and start values at 1 January 2027.
