---
id: "003643"
title: "An approver and a manager choose the employees at the start of the head"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# An approver and a manager choose the employees at the start of the head

For a holder of `org.staff.approve` or `org.staff.manage`, the head of the page must start with a selection: the own data ("Meine Zeiten"), all employees ("Alle Beschäftigten") and each employee by name. A person without these two permissions must get no selection. A person without an employment must get no option for the own data, and the page must open with all employees. The selection must show no count. An employment that ended must be an option only for a holder of `org.staff.manage`.

With one employee chosen, the page must show the calendar of that employee with the same levels and panels as the own, within the read rule of (spec 003602):

- A holder of `org.staff.manage` must get each action of the page for that employee that the rules of the feature give (spec 003605, 003612, 003613, 003615, 003619, 003621), and no clock.
- A holder of only `org.staff.approve` must see the absences, the sums and the state of each month, no time entry and no day summary, and must not get the level `Woche`.
- No person must get a decision on the own data (spec 003603).

Reason: Most persons see only the own time, so they get no control that they cannot use. One selection in place of areas keeps the page one calendar for each person that it shows.

Test: A frontend unit test opens the page as an employee and finds no selection. As a holder of `org.staff.approve` it finds the three kinds of options, chooses an employee and finds the bands, no day summary and no level `Woche`.
