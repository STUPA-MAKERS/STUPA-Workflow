---
id: "003386"
title: The Kostenstelle picker shows the Ist of an income Titel
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "frontend/src/app/pages/budget/cost-centre-select/cost-centre-select.component.spec.ts:CostCentreSelectComponent"
implementation:
  - frontend/src/app/pages/budget/cost-centre-select/cost-centre-select.component.ts
  - frontend/src/app/pages/budget/cost-centre-select/cost-centre-select.component.html
scope:
  - frontend/src/app/pages/budget/cost-centre-select
---

# The Kostenstelle picker shows the Ist of an income Titel

A row of the Kostenstelle picker shows the free amount of its fiscal year ("2.750,00 € frei"). For a Kostenstelle that is income in that fiscal year (spec 001260) the row must instead show "Ist {actual}", for example "Ist 120,00 €" (spec 001261). This row never has the error colour.

Reason: "frei" is the money that you can still spend. An income Titel has no such money, so the free amount read as 0 € or as spendable income.

Test: The picker test reads the amount of an income row.
