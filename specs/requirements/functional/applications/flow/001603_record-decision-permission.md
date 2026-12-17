---
id: "001603"
title: Recording a decision made outside the platform needs its own permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/migrations/versions/c5e19a7d3b42_decisions_outside_and_amend.py
  - backend/app/modules/flow/router.py
scope:
  - backend/app/modules/flow
  - backend/app/modules/admin
  - frontend/src/app/pages/admin
---

# Recording a decision made outside the platform needs its own permission

The permission `org.application.decision.record` must exist in the permission catalogue. A new installation must give it to no role; an admin gives it to a role. An installation keeps the roles that an earlier migration gave it. The button `Beschluss erfassen` (`Record decision`) must show only on an Antrag in a vote state and only to a person with this permission.

Reason: The Finanzreferat and the Haushaltsbeauftragte record the decisions of the teams. `org.application.status.force` is too wide for this job, because it skips the flow.

Test: A backend unit test checks that a person without the permission gets 403.
