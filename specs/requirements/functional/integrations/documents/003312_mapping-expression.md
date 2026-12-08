---
id: "003312"
title: A mapping reads a field with a JsonLogic expression
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A mapping reads a field with a JsonLogic expression

The expression of a field must be JsonLogic, evaluated by the evaluator of the platform without `eval` (spec 000285). The data of the expression must be the view of the source element. The first kind of source must be the Antrag, with its fields and the answers of its form. A field without an expression must stay empty for the person who fills the form (spec 003313).

Reason: A path `{"var": "answers.title"}` covers the most fields, and JsonLogic also joins or computes values without code.

Test: A unit test evaluates a path and a `cat` expression against the view of an Antrag.
