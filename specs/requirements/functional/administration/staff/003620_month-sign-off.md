---
id: "003620"
title: "The approver signs off or returns a month"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The approver signs off or returns a month

A holder of `org.staff.approve` must be able to sign off or return a closed month of a different person (spec 003603). A return must need a reason of 1 to 500 characters and must set the month to `open`. A sign-off must set the month to `signed_off` and must lock it. While the feature `documents` is on, the sign-off must make the month record (spec 003624).

Reason: The approver confirms the month of the employee. A mistake goes back to the employee with a reason.

Test: A backend unit test returns a month without a reason and gets 422. A sign-off makes one document. A sign-off of an open month gets 409.
