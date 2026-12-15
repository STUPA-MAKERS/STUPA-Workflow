---
id: "003501"
title: The button group has the variant path with arrow gaps
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - src/lib/button-group
---

# The button group has the variant path with arrow gaps

`app-button-group` must have the variant `path` for a path of pages. Its segments have the look of the segments of a button group (spec 001356), with these differences: each segment except the last ends in a tip that points to the right, and each segment except the first has a notch on the left that takes the tip of the segment before it. The gap between two segments has the shape of a V that opens to the left, so the path reads as an arrow to the right. The tips, the notches and the outer ends are rounded. The last segment is selected. The variant works in every display setting, very high contrast included.

Reason: A path of pages in the look of the other button groups, that shows its direction.

Test: A unit test and a jest-axe test of `app-button-group` with `variant="path"`, and a style test of the tips and notches.
