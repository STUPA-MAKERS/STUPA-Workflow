---
id: "001352"
title: In very high contrast, a head group is yellow with black gaps
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
---

# In very high contrast, a head group is yellow with black gaps

While "Hoher Kontrast" is on, each button of a head group (spec 001350) must have a yellow fill and black text, so the 2 px gaps show black between the buttons. A selected button (spec 001351) must be black with yellow text and a 2 px yellow edge. A disabled button must be black with white text and a dashed 2 px white edge, as every disabled control (spec 000605). The focus ring of very high contrast stays on a focused button.

This is an exception to (spec 000615) for the head group: there the open state of a menu button is the yellow fill and the closed state the edge.

Reason: The group reads as one yellow control. A black button in it is the one that differs, so the open state is the black one.

Test: none yet; the screenshots in the a11y views show the group.
