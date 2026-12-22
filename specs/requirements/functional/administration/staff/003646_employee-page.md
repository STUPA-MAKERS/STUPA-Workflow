---
id: "003646"
title: "The employments are a list page of the administration with a sub page per employment"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
implementation: null
scope:
  - frontend/src/app/
---

# The employments are a list page of the administration with a sub page per employment

The page `/admin/employments` must be the list of the employments for a holder of `org.staff.manage` (spec 003905). The page must have the layout of the other list pages of the administration and must hold nothing but this list: one row per employment with the name of the person and the start, and the employments that ended at the end of the list with their end. The page must have the action that makes an employment (spec 003604): a dialog with the account and the start, and then the sub page of the new employment. A press on a row must open the sub page `/admin/employments/<id of the employment>`.

The sub page must have the layout of the sub page of a team in the administration, with the same width and the same distances: the back action to the list, the name of the person as the heading and these sections in this order. All parts of one employment stay on this one page:

| Section | Content |
| --- | --- |
| Beschäftigung | The start, the end and the value sets: the date from which a set is valid, the SOLL of each weekday and the vacation days per year (spec 003604) |
| Startwerte | The start values with date, time credit and remaining vacation (spec 003618) |
| Korrekturen | The corrections with date, amount and reason (spec 003616) |
| Anspruch | The entitlement of each year, the proposal of a partial year with its mark and the action to confirm or change it (spec 003617) |

Each add and each change must open as a dialog (spec 003645). The head of the sub page must have the action to delete the employment (spec 003604). While a sub page is open, the entry "Beschäftigte" must stay marked in the list of the administration. Both pages must be screens of the ui-kit. The headings of the sections must show no count. Each person without `org.staff.manage` must get the page for a missing element at both addresses (spec 003601). The page of the calendar must have no page of an employment.

Reason: The values of an employment change seldom and are no data of a day, so they belong to the administration and not to the calendar. All values of one employment are one subject, so they stay on one sub page. The pages look like each other page of the administration.

Test: A frontend unit test opens `/admin/employments` as a holder of `org.staff.manage` and finds one row per employment and the action for a new employment. It opens a row and finds the four sections in this order and the back action to the list. A holder of only `org.staff.approve` gets the page for a missing element.
