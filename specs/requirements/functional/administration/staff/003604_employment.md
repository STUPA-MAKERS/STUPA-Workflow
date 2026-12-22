---
id: "003604"
title: "An employment has values that are valid from a date"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An employment has values that are valid from a date

A holder of `org.staff.manage` must be able to make and change an employment for an active account: the start, an optional end and a list of value sets. Each value set must have a date from which it is valid, the SOLL in hours and minutes for each weekday from Monday to Sunday and the vacation days per calendar year. For a day, the platform must use the value set with the latest date on or before the day. A new value set must not change the sums of a day before its date. A day before the start or after the end must have no SOLL. An account must have at most one employment (409). An employment with a time entry, an absence or a month must not be deleted (409).

When the account of an employment is no longer active, the data must stay, and each holder of `org.staff.manage` must still read and change it.

Reason: A change of the contract must not change old months. A person who left still has months that the organisation must keep (spec 003628).

Test: A backend unit test adds a value set with a lower SOLL from 1 March and finds the old SOLL in February and the new SOLL in March. A second employment for the same account gets 409.
