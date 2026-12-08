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

The source of a value must be a field of the source element, or a JsonLogic expression, evaluated by the evaluator of the platform without `eval` (spec 000285). The data of the expression must be the view of the source element. The first kind of source must be the Antrag, with its fields and the answers of its form. The source of the rows of a table must give a list, and the source of a column must read one entry of that list. A value of the kind `date`, `iban`, `bic`, `student-id` or `amount` (rule 000060 of STUPA-MAKERS/templates) must get the text of its source as its `value`. A value without a source must stay as the recommended content gives it for the person who fills the form (spec 003313).

Reason: A field such as `answers.title` covers the most values, and JsonLogic also joins or computes values without code.

Test: A unit test evaluates a field, a `cat` expression and the rows of a table against the view of an Antrag, and fills a value of the kind `date`.
