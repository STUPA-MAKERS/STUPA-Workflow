---
id: "003494"
title: The wizard screen is one window high with a wide sheet
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - screens
---

# The wizard screen is one window high with a wide sheet

On a desktop, the wizard screen (spec 002243) must be one window high. The page title and the stepper stand in the column on the left. The sheet must take the rest of the width, without a width cap. In the sheet, only the body of the step scrolls: "Schritt n von m", the step title and the footer with "Zurück" and "Weiter" stay in place. The body must cut hard 20 px under the step title, without a fade. In the choice step, the text of a group stands above the options of the group. The phone layout does not change.

Reason: The sheet of 760 px left a large empty area on a wide window, and the step was a long page.

Test: Unit tests of `app-wizard-screen` at narrow and wide width check the sheet width, the scroll area and the fixed footer.
