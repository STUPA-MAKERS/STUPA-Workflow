---
id: "003602"
title: "Each right reads only its part"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Each right reads only its part

The feature must answer only this data to a person:

| Right | Reads |
| --- | --- |
| `staff.use` | The own employment, time entries, absences, requests, months, balances and documents |
| `staff.view_absences` | Of the other employees only the name and the span of each approved absence, without the kind |
| `staff.approve` | Of each employee the requests, the absences with their kind except a kind with the effect "IST = SOLL" (spec 003610), the months with their sums and the documents. No single time entry. |
| `staff.manage` | All data of the feature |

A person with several rights reads the union. Each other read must answer 404.

Reason: An employee must not see the data of the others. The approver needs the requests and the month sums, but not the single times of the day and not a sickness.

Test: A backend unit test reads the time entries of an employee as a holder of `staff.approve` and gets 404. It reads the month of the employee and gets the sums.
