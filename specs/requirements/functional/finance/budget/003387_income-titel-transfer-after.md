---
id: "003387"
title: The transfer form shows the Ist after the transfer for an income Titel
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "frontend/src/app/pages/expenses/transfer-form/transfer-form.component.spec.ts:TransferFormComponent"
implementation:
  - frontend/src/app/pages/expenses/transfer-form/transfer-form.component.ts
  - frontend/src/app/pages/expenses/transfer-form/transfer-form.component.html
scope:
  - frontend/src/app/pages/expenses/transfer-form
---

# The transfer form shows the Ist after the transfer for an income Titel

The transfer form shows below each leg "Frei danach" with the free amount now (struck through) and after the transfer. When a leg is a Kostenstelle that is income in the fiscal year (spec 001260), the line must read "Ist danach" with the Ist now and after the transfer. As a target, the Ist rises by the amount. As a source, the Ist falls by the amount, because the transfer books a Rückzahlung (spec 001261).

Reason: A transfer books an expense on the source and an income on the target, so it changes the Ist of an income Titel. The free amount has no meaning for such a Titel.

Test: The form test reads "Ist danach" of an income Titel as source and as target.
