---
id: "003322"
title: A pick field looks like a select and opens a dialog of the app
kind: non-functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-09
scope:
  - src/lib
---

# A pick field looks like a select and opens a dialog of the app

A field whose value the person picks in a dialog of the app (an element to link, for example the source of a document) must be an `app-pick-field` of the kit. It must look like a closed `app-select`: the filled field of the kit with its label, the chosen text as its value, a placeholder while nothing is chosen, and the chevron at the end. It has the states of a field: invalid with its error text, disabled, and required with its mark.

A tap, Enter or Space on the field must emit `open`; the app then opens its dialog and gives the chosen text back. With a value and without `required`, the field must show a clear button before the chevron that emits `clear`. The field is a button with the label of the field as its name and the value as its description, and it has `aria-haspopup="dialog"`.

An app form puts the pick field into a `slot` field (spec 002255). An app template must not build such a field from a field row, a chip and a text button.

Reason: A field that is built from other parts does not look like the fields around it. The picker of the app keeps its server search, and the field keeps the look of every other field.

Test: Unit tests of `app-pick-field`: the label, the value and the placeholder, `open` on a click and on Enter, `clear`, the invalid and the disabled state, and the jest-axe test.
