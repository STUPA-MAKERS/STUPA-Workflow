---
id: "000815"
title: The detail of Planung shows the plan or one line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-14
tests:
  - "frontend/src/app/pages/budget/plan/budget-plan.component.spec.ts:BudgetPlanComponent"
implementation:
  - frontend/src/app/pages/budget/plan/budget-plan.component.ts
scope:
  - frontend/src/app/pages/budget
---

# The detail of Planung shows the plan or one line

In the view Planung the detail of the top-level Kostenstelle must show the steps (spec 000806), the sums (spec 000807) and the tables (spec 000808). The detail of a different Kostenstelle must show its Ansatz, the Ansatz and the Ist of the year before, the Erläuterung, the Vermerke and a table of its child Kostenstellen. The head of the detail must follow (spec github.com/STUPA-MAKERS/ui-kit:000670).

Reason: The detail pane uses the full width for the plan, and a line needs room for its Erläuterung.

Test: The component tests select the budget and a Kostenstelle below it and read the detail.
