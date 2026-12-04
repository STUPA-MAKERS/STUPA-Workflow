---
id: "003239"
title: A tight dialog without a footer keeps the space at its bottom
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - src/lib/dialog/dialog.component.scss
scope:
  - src/lib/dialog
---

# A tight dialog without a footer keeps the space at its bottom

A kit dialog with the tight body (`body="tight"`) and no footer must keep the space below its
body that the footer would give: 24px on a wide screen, 16px on the sheet of a phone. The
content of the body must not touch the bottom edge or the rounded corners of the dialog. With a
footer, the tight body stays without space below it.

Reason: The dialog "Beobachter:innen" has a tight body and no footer. Its field "E-Mail-Adresse"
and the button "Hinzufügen" sat on the bottom edge and cut into the rounded corner (Frederik,
2026-12-01: "Spacing at bottom bugged").

Test: The spec of `DialogComponent` expects the body as the last part of a dialog without
actions. Screenshot of the dialog "Beobachter:innen" on a wide screen and on a phone: the field
sits 24px (16px) above the bottom edge.
