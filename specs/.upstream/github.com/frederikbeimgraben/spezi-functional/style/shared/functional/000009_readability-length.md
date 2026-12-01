---
id: "000009"
title: An expression has at most 8 lines
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - specs/
---

# An expression has at most 8 lines

An expression must have at most 8 lines. Code must split a longer expression into named locals or a named helper function. A docstring and a literal that holds only constant values, for example a tuple of texts, do not count.

Reason: The body shape (spec 000001) makes code easier to read only without one long expression.
