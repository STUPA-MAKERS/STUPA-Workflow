---
id: "003379"
title: A field of a repeat row can depend on another field of the row
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "screens/src/form/form.component.spec.ts:FormComponent"
implementation:
  - src/lib/form/form.types.ts
  - screens/src/form/form.rules.ts
  - screens/src/form/form.component.ts
  - screens/src/form/form.component.html
scope:
  - screens/src/form
  - src/lib/form
---

# A field of a repeat row can depend on another field of the row

A field of a `repeat` field (spec 002255) can have the setting `shownWhen` with the key of another field of the same row and a list of values. `app-form` must show the field only while the other field of its row has one of these values. A field that is not shown must not be checked, and its value must not be in the value of the row. Each row must apply the setting to its own values only. The setting must not apply to a field outside a `repeat` field.

Reason: A row of the form editor has settings that only one value kind uses, for example the options of a choice. Without this setting, each row shows all of them, also the empty settings that have no effect.

Test: Unit tests of `app-form`: a field with `shownWhen` shows only in a row whose other field has one of the values, it shows when the person changes that field, and the value of a row without the field has no key for it.
