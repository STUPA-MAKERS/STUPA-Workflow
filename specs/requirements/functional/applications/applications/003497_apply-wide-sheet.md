---
id: "003497"
title: Antrag stellen is one window high with a wide sheet
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation:
  - frontend/src/app/features/apply/apply-wizard.component.scss
scope:
  - frontend/src/app/features/apply
---

# Antrag stellen is one window high with a wide sheet

The page "Antrag stellen" must have the layout of the wizard screen (spec github.com/STUPA-MAKERS/ui-kit:003494), for a signed-out and for a signed-in person: one window high, the stepper on the left, a sheet without a width cap, only the body of the step scrolls with a hard cut 20 px under the step title, and "Zurück" and "Weiter" stay at the foot of the sheet. The text of a group stands above its Antragsarten.

Reason: The sheet of 760 px left a large empty area on a wide window, and the step was a long page.

Test: A style test of the wizard checks the sheet without a width cap and the scroll area of the body.
