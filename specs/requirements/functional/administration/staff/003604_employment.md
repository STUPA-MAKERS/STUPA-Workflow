---
id: "003604"
title: "An employment has values that are valid from a date"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An employment has values that are valid from a date

A holder of `staff.manage` must be able to set an employment for an active account: the start, an optional end and a list of value sets. Each value set must have a date "gültig ab", the SOLL in hours and minutes per weekday Monday to Sunday and the vacation days per calendar year. For a day, the platform must use the value set with the latest "gültig ab" on or before the day. A new value set must not change the sums of a day before its "gültig ab". A day before the start or after the end must have no SOLL. An account must have at most one employment at a time.

Reason: A change of the contract must not change old months.

Test: A backend unit test adds a value set with a lower SOLL from 1 March and finds the old SOLL in February and the new SOLL in March.
