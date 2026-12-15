---
id: "003522"
title: The panes of a decision and a protocol have their action in the page header
kind: non-functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - frontend/src/app/features/public-protocols/public-decision-detail.component.html
  - frontend/src/app/features/public-protocols/public-protocol-detail.component.html
  - frontend/src/app/features/public-protocols/public-decision-box.component.html
scope:
  - frontend/src/app/features/public-protocols
---

# The panes of a decision and a protocol have their action in the page header

The pane of a decision (spec 003503) and the pane of a protocol (spec 003502) must start with the page header of the kit. Its action is a button of the action button group: "Protokoll" with the icon of a file in the pane of a decision, and "PDF" with the icon of a file in the pane of a protocol. Above the width of a phone, the header shows the title on the left and the action at the top right; the pane of a decision shows the meeting line below the question. On a phone the action stands in the bar of the pane, opposite the back arrow, and the pane shows the title, and for a decision the meeting line, below the bar. The decision box in the pane of a decision must not show its head "Beschluss" and must not repeat the question. On a phone, the counts of each decision box, in the pane of a decision and in a protocol, must stand in three columns of the same width, and the result must stand in a row of its own below the counts, at the start of the row. The box keeps the full width of the pane.

Reason: Both panes place their action like the signed-in pages, and the counts of a box do not break into loose rows on a phone.

Test: Frontend unit tests find the action "Protokoll" in the page header of the pane of a decision and "PDF" in the pane of a protocol, and no head "Beschluss" in the box of a decision. A style test finds the grid of three columns for the counts on a phone.
