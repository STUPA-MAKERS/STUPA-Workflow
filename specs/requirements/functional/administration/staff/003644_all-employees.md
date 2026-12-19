---
id: "003644"
title: "The view of all employees shows the persons as rows, the queue and the months"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The view of all employees shows the persons as rows, the queue and the months

With all employees chosen (spec 003643), the grid must be the rows view of the ui-kit (spec github.com/STUPA-MAKERS/ui-kit:003654) with one row per employee. The level `Woche` must show the seven days of the week as columns, the level `Monat` the days of the month. Each row must show the name, the absences as bands and the days without SOLL with the looks of (spec 003637). A row must show no time entry and no day summary. For a holder of `org.staff.manage`, the row must show the sum of the SOLL of a week below the name.

A press on the name must open the sub page of the employee (spec 003646) for a holder of `org.staff.manage`, and the calendar of the employee for each other person. A press on a day of a row must open the level `Monat` of that employee with that day chosen.

The panel must be the queue with two lists:

| List | Rows | Actions of a holder of `org.staff.approve` |
| --- | --- | --- |
| Requests | Each open request of a different person: the name, the kind, the span, the work days, the balance after the request, the marks of (spec 003603, 003614) and the sender (spec 003612) | Reject (spec 003645) and approve |
| Closed months | Each closed month of a different person: the name, the month, the IST, the SOLL and the difference | Return (spec 003645) and sign off (spec 003620) |

A holder of `org.staff.manage` without `org.staff.approve` must see both lists without the actions. The headings of the lists must show no count.

Below the grid, the page must show a table with one row per employee and one column for the shown month and for each of the two months before it. A cell must show the state and the difference of that month. A press on a cell must open that month of the employee. On the level `Jahr`, this table must take the place of the grid and must have the twelve months of the shown year.

For a holder of `org.staff.manage`, the head must have an action that makes an employment (spec 003604): a dialog with the account and the start, and then the sub page of the new employment.

Reason: The approver must see who is absent on the same days before a decision, so the queue stands beside the grid of all persons. The table shows which months still wait.

Test: A frontend unit test opens the view as a holder of `org.staff.approve` and finds one row per employee, a request with the two actions and the table with three months. As a holder of only `org.staff.manage` it finds the lists without actions and the name as a link to the sub page.
