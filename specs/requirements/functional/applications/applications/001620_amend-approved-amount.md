---
id: "001620"
title: An approved Antrag takes a changed approval
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/applications/amend.py
  - backend/app/modules/applications/amend_router.py
  - frontend/src/app/pages/applications/amend-amount-dialog/amend-amount-dialog.component.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# An approved Antrag takes a changed approval

A person with the permission `application.amend_decision` must be able to change the approval of an Antrag in a state with the flag `Bewilligt`: the approved amount and the conditions (`Auflagen`). The menu ⋮ of the Antrag must open the dialog `Bewilligung bearbeiten` (`Edit approval`). The dialog must show the approved amount and the conditions, preset with the valid decision (spec 000132). It must ask for a reason of at least 10 characters and the decision that allows the change: the date and the Gremium. The reason, the date and the Gremium are required also when only the conditions change. A change that keeps the amount and the conditions must get 422 `approval_unchanged`. The change must write a new decision with the new amount and the new conditions that replaces the old one.
The state of the Antrag must not change. A new installation must give the permission to no role; an admin gives it to a role. An installation keeps the roles that an earlier migration gave it.

Reason: Prod data holds 5 Folgeanträge only for small extra costs, one of them for 22 €, and one detour through the draft state. A Gremium can also change the conditions of an approval later.

Test: A backend integration test changes the amount, then only the conditions, and checks the new decision, the old decision and the unchanged state. A backend unit test sends the same amount and the same conditions and gets 422 `approval_unchanged`.
