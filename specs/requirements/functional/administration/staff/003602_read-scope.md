---
id: "003602"
title: "Each person reads only the own part of the data"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Each person reads only the own part of the data

The feature must answer only this data to a person:

| Who | Reads |
| --- | --- |
| A person with an employment | The own employment, time entries, absences, requests, months, balances and documents |
| A holder of `org.staff.absence.view` | Of each other employee only the name and the span of each approved absence, without the kind and without the remark |
| A holder of `org.staff.approve` | Of each employee the requests, the approved absences with their span, the kind of an absence only when the kind needs a decision (spec 003610), the months with their sums and the documents of the requests and the months. No single time entry outside a month record. |
| A holder of `org.staff.manage` | All data of the feature |
| A holder of `org.admin.staff.manage` | The settings of the feature and no data of an employee |

A person with several rows reads the union. Each other read must answer 404.

Reason: An employee must not see the data of the others. The approver needs the requests and the months, but not a kind that needs no decision, because such a kind can be a sickness.

Test: A backend unit test reads the time entries of an employee as a holder of `org.staff.approve` and gets 404. It reads the month of the employee and gets the sums. It reads an absence of a kind without a decision and finds the span without the kind.
