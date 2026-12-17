---
id: "003603"
title: "Nobody decides on own data"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Nobody decides on own data

A person must not decide on a request of the own absence, must not sign off or return the own month and must not correct the own locked month (spec 003621), also with `staff.approve` or `staff.manage`. Such an action must answer 403 `own_staff_decision`. The page must not show the action for the own data.

Reason: Four eyes: an approver who is also employed must not approve the own vacation.

Test: A backend unit test lets an employee with `staff.approve` approve the own request and gets 403.
