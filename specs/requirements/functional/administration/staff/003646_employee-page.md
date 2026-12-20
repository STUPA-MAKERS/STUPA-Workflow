---
id: "003646"
title: "The employments are a page of the administration with a sub page per employment"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-20
implementation: null
scope:
  - frontend/src/app/
---

# The employments are a page of the administration with a sub page per employment

The administration must have one entry "Beschäftigte" in the group of the persons and one page `/admin/employees` for a holder of `org.staff.manage`, while the feature is on. A holder of only `org.staff.manage` must see the administration in the navigation. The page must be the list of the employments with the layout of the other list pages of the administration: one row per employment with the name of the person and the start, and the employments that ended at the end of the list with their end. The page must have the action that makes an employment (spec 003604): a dialog with the account and the start, and then the sub page of the new employment. A press on a row must open the sub page `/admin/employees/<id of the employment>`.

The sub page must have the layout of the other sub pages of the administration: the back action to the list, the name of the person as the heading and these sections in this order:

| Section | Content |
| --- | --- |
| Beschäftigung | The start, the end and the list of the value sets: the date from which a set is valid, the SOLL of each weekday and the vacation days per year (spec 003604) |
| Startwerte | The list of the start values with date, time credit and remaining vacation (spec 003618) |
| Korrekturen | The list of the corrections with date, amount and reason (spec 003616) |
| Anspruch | The entitlement of each year, the proposal of a partial year with its mark and the action to confirm or change it (spec 003617) |

Each add and each change must open as a dialog (spec 003645). The sub page must have the action to delete the employment (spec 003604). Both pages must be screens of the ui-kit. The headings of the sections must show no count. Each person without `org.staff.manage` must get the page for a missing element at both addresses (spec 003601).

Reason: The values of an employment change seldom and are no data of a day, so they belong to the administration and not to the calendar. An entry of its own makes them easy to find, and the pages look like each other page of the administration. The settings of the feature (spec 003636) keep their own permission.

Test: A frontend unit test opens `/admin/employees` as a holder of `org.staff.manage` and finds one row per employment and the action for a new employment. It opens a row and finds the four sections in this order and the back action to the list. A holder of only `org.staff.approve` gets the page for a missing element.
