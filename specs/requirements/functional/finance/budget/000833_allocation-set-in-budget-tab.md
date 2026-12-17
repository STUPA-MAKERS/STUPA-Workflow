---
id: "000833"
title: The allocation of a year without a plan in force is set in the Haushalt tab
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "frontend/src/app/pages/budget/budget-dashboard.component.spec.ts:BudgetDashboardComponent"
implementation:
  - frontend/src/app/pages/budget/budget-dashboard.component.ts
scope:
  - frontend/src/app/pages/budget
---

# The allocation of a year without a plan in force is set in the Haushalt tab

For a fiscal year without a plan, and for a year whose plan has no version in force yet (spec 000854), the detail of a selected Kostenstelle in the view Bewirtschaftung must let a person with `org.finance.budget.configure` set its allocation. A year with a version in force must not offer the field (spec 000798).

Reason: A budget without a Haushaltsplan has no Ansatz. Its allocation is set by hand, and Verwaltung no longer lists its Kostenstellen (spec 000828).

Test: The component tests set the allocation in a year without a plan and in a year with a draft only, read a refused save and open a year with a plan in force.
