---
id: "000831"
title: A Kostenstelle is edited in the Haushalt tab
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "frontend/src/app/pages/budget/cost-centre/cost-centre-settings.component.spec.ts:CostCentreSettingsComponent"
  - "frontend/src/app/pages/budget/budget-dashboard.component.spec.ts:BudgetDashboardComponent"
  - "frontend/src/app/pages/budget/plan/budget-plan.component.spec.ts:BudgetPlanComponent"
implementation:
  - frontend/src/app/pages/budget/cost-centre/cost-centre-settings.component.ts
  - frontend/src/app/pages/budget/budget-dashboard.component.ts
  - frontend/src/app/pages/budget/plan/budget-plan.component.ts
scope:
  - frontend/src/app/pages/budget
---

# A Kostenstelle is edited in the Haushalt tab

The detail of a selected Kostenstelle in the Haushalt tab must show the section "Kostenstelle" with its key, its name, its colour, the switch "Aktiv", the team that sees it and the team that decides. The section must show no side (spec 000853). When the person selects another Kostenstelle, each field must show the saved value of that Kostenstelle, also after a text that was typed and not saved. A person with `org.finance.budget.configure` must change each field there, and the platform must save a field when the person leaves it. An empty key or name must show the saved text again and save nothing. A key or a name that the rules of the path key refuse (spec 000246) must show the cause below the field and save nothing.
A refused save must show its cause and the saved value of its field again, also in a select and in the switch, and it must show its cause once. A tree read that fails after a refused save must show no message of its own on the tab Bewirtschaftung, because a phone shows one message at a time and the cause of the refusal must stay. A person without `org.finance.budget.configure` must not see the section. In a Haushalt with the plan switch on, the key and the name must change only in a draft version (spec 000877). The state of the plan version must not lock the other fields.

Reason: The settings of a Kostenstelle stand beside its amounts, so one place holds all that a person sets on it.

Test: One test of the tab Bewirtschaftung fails the tree read after a refused save and reads no message. The component tests change each field and leave it, type a key and a name that the rules refuse, and read the fields after a refused save, also the select of a team. One test types a text that is not saved and gives the section another Kostenstelle with the same values. One test closes the section after the leave of a field whose save is then refused and reads one request.
