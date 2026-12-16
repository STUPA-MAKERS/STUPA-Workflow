---
id: "003800"
title: The body of the wizard scrolls in a round frame
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - screens/src/wizard-screen/wizard-screen.component.scss
scope:
  - screens
---

# The body of the wizard scrolls in a round frame

On a desktop, the body of a step of the wizard screen (spec 003494) must scroll in a frame with round corners (`--radius-field`, 14px).
The frame must be exactly as wide as the content, so that each row cuts fully round at the corners (as the body of a dialog, spec 003244).
The focus ring of an option row stands inside the row, so that the edge of the frame does not cut it.
The content must cut hard at the edge of the frame, also at its round corners (spec 000193), and never at a straight line across the whole sheet.
The sides of the frame must line up with the buttons of the footer: 24px inside the sheet, on a wide and on a narrow window.
The frame must start 20px under the step title, as before.
The step title, the titles and texts of the groups, the rows and the buttons of the footer must start on one line, 24px inside the sheet (the groups take no inset, `--section-inset: 0`).
In the choice step, the gap between the blocks (the groups, the types without a group and "Folgeantrag", spec 001185) must be 20px.
The frame must end directly at the footer, without a space between them; the padding of the footer (14px) is the only space above its buttons.
Below the buttons of the footer the space must be as large as beside them (24px).
Apart from the gap between the blocks and the inset of the groups, the phone layout does not change.

Reason: On "Antrag stellen", the rows of the Antragsarten were cut at a straight line above the footer (Frederik, 2026-12-16: "Innere Scroll-Area muss abgerundet schneiden!").
A dialog has the same frame (spec 003244).
A frame 6px wider than the rows cut them only partly round (Frederik, 2026-12-16: "falsch gerundet. Nur partiell gerundet.").
A space of 28px between the frame and the footer was too much (Frederik, 2026-12-16: "warum ist hier so viel Platz dazwischen?!"), and the space below the buttons was smaller than beside them (Frederik, 2026-12-16: "platz unterhalb von button größer, sodass seitlich und unten gleich").
A frame 36px inside the sheet did not line up with the buttons at 24px (Frederik, 2026-12-16: "rechte kante misaligned mit button/zu schmal").
The space that was too much in the scroll area was the gap of 32px between the groups (Frederik, 2026-12-16: "der überschüssige Platz ist innerhalb des scroll containers", picked 20px).
The step title, the group titles and the rows started at three different lines (Frederik, 2026-12-16: "Alignment von Schritt-Titel und Inhalt ist all over the place").

Test: Screenshots of the step "Antragsart wählen" with more Antragsarten than fit, scrolled to the middle.
They show a wide and a narrow window, the light and the dark theme and the very high contrast mode.
In each one the rows cut at round corners above the footer and below the step title.
