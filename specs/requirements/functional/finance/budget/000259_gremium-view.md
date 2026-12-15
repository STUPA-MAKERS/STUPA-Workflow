---
id: "000259"
title: Team members see the cost centres of their team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/budget/test_budget_plan.py:test_the_gremium_of_the_view_must_exist"
implementation:
  - backend/app/modules/budget/access.py
  - backend/app/modules/budget/tree/view.py
  - backend/app/modules/budget/tree/nodes.py
scope:
  - backend/app/modules/budget
---

# Team members see the cost centres of their team

Without a budget permission, a person must see only the subtrees whose `view_gremium_id` is a team of which the person is a member (spec 003519). The view must not depend on a feature of the team. A request that sets `viewGremiumId` to an id that is no team must answer 422 `view_gremium_invalid`.

Reason: An id that names no team gives the view to nobody, and the database refuses it with an error that the person cannot read.

Test: The integration test sets the team of the view to a team and to an unknown id. A member of the team reads the subtree with each feature of the team off.
