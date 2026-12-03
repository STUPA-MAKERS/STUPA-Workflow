---
id: "003244"
title: The body of a dialog scrolls in a round frame
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - src/lib/dialog/dialog.component.scss
scope:
  - src/lib/dialog
---

# The body of a dialog scrolls in a round frame

The body of a kit dialog must scroll in a frame with round corners (`--radius-field`, 14px).
The frame must be exactly as wide as the content: 24px inside the sides of the dialog on a wide screen, 16px on the sheet of a phone.
The content must cut hard at the edge of the frame, also at its round corners (spec 000193).
The frame must start directly below the head, so that the content cuts at the lower edge of the head.
At rest the content must start 16px below the head, with that space inside the frame.
The space below the frame must stay as the space of the body was before.
A tight body (`body="tight"`) keeps no space above and below its frame, except at the bottom of a dialog without a footer (spec 003239).

Reason: In the detail of a Termin the list "Antworten" scrolled under the footer and was cut at a straight line with square corners.
Everywhere else a scroll area cuts at a round edge (Frederik, 2026-12-01: "Innere Box (um Scroll-Area) muss (wie überall anders auch) rounded corners haben.").
A frame 16px below the head cut the content in the middle of the dialog (Frederik, 2026-12-01: "Oben ist Eingeladen abgeschnitten").

Test: Screenshots of the detail of a Termin with a long list "Antworten", scrolled to the middle.
They show a wide screen and a phone, the light and the dark theme and the very high contrast mode.
In each one the rows cut at round corners above the footer and below the head.
