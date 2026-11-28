---
id: "003145"
title: The delete of a closed Haushaltsplan vote resets its step
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - backend/app/modules/voting
  - backend/app/modules/budget
---

# The delete of a closed Haushaltsplan vote resets its step

The delete of a closed vote on a Haushaltsplan step must reset the plan:

1. A passed vote passed its step. The step must be open again and wait for its Gremium, so
   the Gremium can vote again. This needs the version still in progress with this step as
   its last passed step; else the delete must answer 409 `plan_step_moved_on`.
2. A refused vote (rejected or tie) sent the version back to the draft. The delete must not
   change the plan: the draft takes its steps again from the first one.

The plan must write the audit entry `budget_plan_step` for the reset.

Reason: A re-vote on a plan step needs the step to wait again. A version in force or replaced
already wrote its allocations, so only the manual state change of the plan undoes it.
