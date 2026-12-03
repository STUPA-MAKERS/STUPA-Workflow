---
id: "001703"
title: The bulk result shows success or error per element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
---

# The bulk result shows success or error per element

The result of a bulk action must list each element with `Erledigt` (`Done`) or its error text. An error at one element must not hide the result of the others.

Reason: A person must see which elements the action changed and which it did not.

Test: Review.
