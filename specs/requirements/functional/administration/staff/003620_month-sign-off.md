---
id: "003620"
title: "The approver signs off or returns a month"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The approver signs off or returns a month

A holder of `staff.approve` must be able to sign off or return a closed month. A return must need a reason of 1 to 500 characters and must set the month to "offen". A sign-off must set the month to "abgezeichnet", make the month record (spec 003624) and lock the month.

Reason: The Vorstand confirms the month of the employee. A mistake goes back to the employee.

Test: A backend unit test returns a month without a reason and gets 422. A sign-off makes a document.
