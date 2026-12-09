---
id: "001610"
title: Every approval asks for the approved amount
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/applications/decision.py
  - backend/app/modules/flow/service.py
  - frontend/src/app/pages/applications/decision-dialog/decision-dialog.component.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# Every approval asks for the approved amount

A manual transition from a state without the flag `Bewilligt` into a state with the flag `Bewilligt` (spec 000571) must open the decision dialog. The dialog must show the field `Genehmigter Betrag` (`Approved amount`), preset with the requested amount. The field is required. The conditions (`Auflagen`) stay optional. The server must refuse such a transition without `approvedAmount` with 422 `approved_amount_required`. A transition between two states with the flag `Bewilligt` must not ask again: it must not open the decision dialog, it must not carry `allowsDecision`, and the server must refuse a decision on it with 422 `decision_not_allowed`. The approved amount and the conditions then stay as they are.

Reason: In prod the approved amount is empty in 79 of 79 Anträge. An empty value means 'as requested', so nobody can see if a person checked the amount.

Test: A backend unit test fires a transition into an approved state without and with `approvedAmount`. A backend test fires a transition between two approved states with a decision (422) and without one (no change of the approved amount), and checks `allowsDecision` for both kinds of transition. A frontend test fires a transition between two approved states without the decision dialog.
