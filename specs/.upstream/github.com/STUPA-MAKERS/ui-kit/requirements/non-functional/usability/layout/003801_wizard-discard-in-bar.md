---
id: "003801"
title: On a phone the wizard discards its draft from the bar
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - screens/src/wizard-screen/wizard-screen.component.ts
  - screens/src/wizard-screen/wizard-screen.component.html
scope:
  - screens
---

# On a phone the wizard discards its draft from the bar

On a phone with the bar of the wizard screen (the back arrow and the title, spec 002243), the button "Entwurf verwerfen" must be an action of that bar, at its right end, opposite the back arrow.
It shows only while there is a draft, and it opens the same confirmation as before.
It must not show a second time below the sheet.
Without the bar (the public frame on a phone), the button stays below the sheet.
On a wider screen the button stays in the footer of the sheet.

Reason: Below the sheet the button took room at the end of the page (Frederik, 2026-12-16: "Das in den Header als Action button mobile").

Test: Unit tests of `app-wizard-screen` on a phone with `leave` check that the bar shows the button while `discard` is set and that no button is below the sheet.
Screenshots of "Antrag stellen" on a phone in the light and the dark theme and the very high contrast mode show the button in the bar.
