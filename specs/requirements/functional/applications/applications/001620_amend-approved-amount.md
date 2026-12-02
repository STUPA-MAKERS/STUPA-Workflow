---
id: "001620"
title: An approved Antrag takes a new approved amount
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/applications/amend.py
  - backend/app/modules/applications/amend_router.py
  - frontend/src/app/pages/applications/amend-amount-dialog/amend-amount-dialog.component.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# An approved Antrag takes a new approved amount

A person with the permission `application.amend_decision` must be able to change the approved amount of an Antrag in a state with the flag `Bewilligt`. The dialog `Genehmigten Betrag ändern` (`Change approved amount`) must ask for the new amount, a reason of at least 10 characters, and the decision that allows the change: the date and the Gremium. The change must write a new decision that replaces the old one (spec 000132) and keeps its conditions.
The state of the Antrag must not change. A new installation must give the permission to no role; an admin gives it to a role. An installation keeps the roles that an earlier migration gave it.

Reason: Prod data holds 5 Folgeanträge only for small extra costs, one of them for 22 €, and one detour through the draft state.

Test: A backend integration test changes the amount and checks the new decision, the old decision and the unchanged state.
