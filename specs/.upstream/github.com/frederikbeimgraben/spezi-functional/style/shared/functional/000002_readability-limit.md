---
id: "000002"
title: An expression is at most three levels deep
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - specs/
---

# An expression is at most three levels deep

An expression must be at most three levels deep. Code must split a deeper expression into named locals or a named helper function.

Reason: The body shape (spec 000001) makes code easier to read only without one long expression.
