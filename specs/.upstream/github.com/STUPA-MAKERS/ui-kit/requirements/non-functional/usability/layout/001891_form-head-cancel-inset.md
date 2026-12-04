---
id: "001891"
title: The label of "Abbrechen" in a form head ends at the side inset
kind: non-functional
status: replaced
owner: frederikbeimgraben
updated: 2026-12-03
replaced_by:
  - "003290"
scope:
  - shell
---

# The label of "Abbrechen" in a form head ends at the side inset

In the head bar of a form (spec 001890), the label of "Abbrechen" must end as far from the end edge as the icon starts from the start edge. The text button has 12px around its label, so its pill stands 12px closer to the edge than the icon: 20px in a pane, where the icon has 32px.

This is the rule of (spec 001341) for the close button of a dialog, applied to a text button.

Reason: The pill of "Abbrechen" stood 32px from the edge, so its label ended 44px from the edge and the button looked pushed inward against the icon at 32px.

Test: A unit test reads the style of the bar and expects the end padding to be the side inset less the 12px of the text button.
