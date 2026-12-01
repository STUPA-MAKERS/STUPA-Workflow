---
id: "000012"
title: A branch with two values is a conditional expression
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - specs/
---

# A branch with two values is a conditional expression

A branch on one value with exactly two outcomes must be a conditional expression when each outcome is a value. This rule does not apply when an outcome is a statement, for example `raise`.

Reason: A conditional expression gives the value in one line, and a `match` for two values adds lines without a gain. A conditional expression cannot hold a statement.
