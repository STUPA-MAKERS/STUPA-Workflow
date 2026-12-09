---
id: "003380"
title: A manual move out of the approved states clears the approval
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/applications/decision.py
  - backend/app/modules/flow/service.py
scope:
  - backend/app/modules/applications
  - backend/app/modules/flow
---

# A manual move out of the approved states clears the approval

A manual transition or a forced move (`Status erzwingen`, spec 001650) into a state without the flag `Bewilligt` (spec 000571) must clear the approval of the Antrag: the valid decision (spec 000132) must lose its validity, and the approved amount and the conditions (`Auflagen`) must be empty. The Antrag then is no longer approved and counts as requested or with 0 € (spec 000572). The status event must name the cleared decision, so that a revert of this status change (spec 000242) makes the decision valid again. A later move into an approved state asks for the approved amount again (spec 001610).

Reason: An Antrag that a person moves back out of the approved states is not approved. An old amount or old conditions would then show an approval that is not valid.

Test: A backend unit test moves an approved Antrag by a transition and by a forced move with an approved amount and conditions into a state without the flag, checks that no decision is valid and the approved amount is empty, then reverts the status change and checks the old decision again.
