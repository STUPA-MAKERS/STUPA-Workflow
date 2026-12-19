---
id: "003641"
title: "The panel of Jahr shows the balances and the absences of the year"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The panel of Jahr shows the balances and the absences of the year

On the level `Jahr`, the panel must show the remaining vacation of the shown year with the carry-over, the entitlement, the taken days and the requested days apart (spec 003616), and the time credit. An entitlement that is a proposal must have the mark of (spec 003617).

Below the balances, the panel must list each absence of the year with its kind, its span, its work days and its state, the latest first. A rejected request must show its reason. An absence with the mark of (spec 003603) or (spec 003614) must show the mark. A press on an absence must open its dialog (spec 003645) with the actions that the person has: withdraw (spec 003612) or cancel (spec 003613). An absence with a document must show a link that opens the document (spec 003625).

Below the absences, the panel must list each correction of the year with its date, its amount and its reason (spec 003616).

Reason: The year is the frame of the vacation, so the balance and the requests stand beside it. The employee must read each correction of the own balances.

Test: A frontend unit test opens the level `Jahr` and finds the carry-over and the entitlement as two values, an absence with the state `requested` and a correction with its reason.
