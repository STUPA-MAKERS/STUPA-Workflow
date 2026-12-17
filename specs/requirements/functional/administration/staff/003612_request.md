---
id: "003612"
title: "An absence of a kind with a decision starts as a request"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An absence of a kind with a decision starts as a request

An employee must be able to request an own absence of a kind that needs a decision. Before the send, the form must show the work days of the span and the remaining vacation or the time credit after the request. An open request must book nothing. A holder of `org.staff.approve` must be able to approve or reject it (spec 003603). An approval must book the absence. A rejection must need a reason of 1 to 500 characters. The employee must be able to withdraw an open request. A decision on a request that is no longer open must answer 409.

While the feature `documents` is on and the assignment for the request is set (spec 003623), the approval must make the document of the request with the name of the employee and the time of the request, and the name of the approver and the time of the decision.

Reason: The request and its decision in the platform take the place of a form on paper.

Test: A backend unit test requests 2 days of a `vacation` kind, finds the remaining vacation unchanged, approves the request and finds 2 days less. A rejection without a reason gets 422. A second decision gets 409.
