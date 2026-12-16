---
id: "003802"
title: Beside the stepper the wizard shows no step line
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - screens/src/wizard-screen/wizard-screen.component.scss
scope:
  - screens
---

# Beside the stepper the wizard shows no step line

Where the wizard screen shows its stepper (a window wider than a phone), the sheet must not show the line "Schritt n von m" above the step title.
The step title stays at the top of the sheet.
On a phone, where the stepper does not show, the line stays.
This replaces the line "Schritt n von m" in the sheet of spec 003494.

Reason: The stepper beside the sheet already shows the step and the number of steps (Frederik, 2026-12-16: "Diesen Text weg. Redundant").

Test: Screenshots of "Antrag stellen" in a wide and a narrow window show no step line, on a phone they show it.
