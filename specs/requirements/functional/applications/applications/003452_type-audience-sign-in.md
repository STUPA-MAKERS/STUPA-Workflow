---
id: "003452"
title: A link to an Antragsart asks a visitor to sign in first
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "frontend/src/app/features/apply/apply-wizard.component.spec.ts:ApplyWizardComponent"
implementation:
  - frontend/src/app/features/apply/apply-wizard.component.ts
scope:
  - frontend/src/app/features/apply
---

# A link to an Antragsart asks a visitor to sign in first

When a visitor who is not signed in opens `/apply/<key>` and the key names no Antragsart of the public list, the wizard must lead to the sign-in, with `/apply/<key>` as the address to return to. After the sign-in, the wizard opens `/apply/<key>` again. When the key then also names no Antragsart of the list, spec 001171 applies.

Reason: A member of a team gets a link to an Antragsart of the team and is often not signed in at that moment. The sign-in must not lose the link. The wizard cannot tell a restricted Antragsart from an unknown key, so it does not disclose which Antragsarten exist.

Test: The wizard test opens `/apply/<key>` without a session and checks the sign-in with the return address, and after the sign-in the form of the type or the toast of spec 001171.
