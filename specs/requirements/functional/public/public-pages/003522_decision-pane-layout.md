---
id: "003522"
title: The pane of a decision has its action in the head and its counts in a grid
kind: non-functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - frontend/src/app/features/public-protocols/public-decision-detail.component.html
  - frontend/src/app/features/public-protocols/public-decision-box.component.html
scope:
  - frontend/src/app/features/public-protocols
---

# The pane of a decision has its action in the head and its counts in a grid

The head of the pane of a decision (spec 003503) must show the question and the meeting line on the left and the link "Zum Protokoll" as a filled button at the top right, like the PDF button of a protocol (spec 003502). On a phone the button must stand below the meeting line and be as wide as the pane, and the question has the size of a heading of level 1. The decision box in the pane must not show its head "Beschluss" and must not repeat the question. On a phone, the counts of each decision box, in the pane and in a protocol, must stand in three columns of the same width, and the result must stand in a row of its own below the counts, at the start of the row.

Reason: The pane of a decision has the same head as the pane of a protocol, and the counts of a box do not break into loose rows on a phone.

Test: A frontend unit test finds the link "Zum Protokoll" in the head of the pane and no head "Beschluss" in its box. A style test finds the grid of three columns for the counts on a phone.
