---
id: "003145"
title: The delete of a closed Haushaltsplan vote resets its step
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "backend/tests/integration/modules/budget/test_budget_plan.py:test_the_delete_of_an_accepted_vote_opens_its_step_again"
  - "backend/tests/integration/modules/budget/test_budget_plan.py:test_the_delete_of_a_refused_vote_keeps_the_draft"
  - "backend/tests/integration/modules/budget/test_budget_plan.py:test_the_delete_of_a_vote_of_a_plan_in_force_is_refused"
implementation:
  - backend/app/modules/budget/tree/plans.py
  - backend/app/modules/budget/plan_rules.py
scope:
  - backend/app/modules/voting
  - backend/app/modules/budget
---

# The delete of a closed Haushaltsplan vote resets its step

The delete of a closed vote on a Haushaltsplan step must reset the plan:

1. A passed vote passed its step. The step must be open again and wait for its Gremium, so
   the Gremium can vote again. When a later step of the version is passed, or the version is
   in force or replaced, the delete must answer 409 `plan_step_moved_on`.
2. When the version is a draft (the refused vote sent it back, or a person did by hand), the
   delete must not change the plan: the draft takes its steps again from the first one.

The plan must write the audit entry `budget_plan_step` for the reset.

Reason: A re-vote on a plan step needs the step to wait again. A version in force or replaced
already wrote its allocations, so only the manual state change of the plan undoes it.
