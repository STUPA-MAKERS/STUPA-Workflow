---
id: "003646"
title: "The employment of a person is a sub page with four sections"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The employment of a person is a sub page with four sections

The address `/staff/employees/<id of the employment>` must be the page of one employment for a holder of `org.staff.manage`. Each other person must get the page for a missing element (spec 003601). The page must have these sections in this order:

| Section | Content |
| --- | --- |
| Beschäftigung | The start, the end and the list of the value sets: the date from which a set is valid, the SOLL of each weekday and the vacation days per year (spec 003604) |
| Startwerte | The list of the start values with date, time credit and remaining vacation (spec 003618) |
| Korrekturen | The list of the corrections with date, amount and reason (spec 003616) |
| Anspruch | The entitlement of each year, the proposal of a partial year with its mark and the action to confirm or change it (spec 003617) |

Each add and each change must open as a dialog (spec 003645). The page must have the action to delete the employment (spec 003604). The back action of the page must lead to the calendar. The page must be a screen of the ui-kit with its sections. The headings of the sections must show no count.

Reason: The values of an employment change seldom and are no data of a day, so they have a place of their own outside the calendar.

Test: A frontend unit test opens the page as a holder of `org.staff.manage` and finds the four sections in this order. A holder of only `org.staff.approve` gets the page for a missing element. The back action opens `/staff`.
