---
id: "003321"
title: A repeat field shows each row as one card
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "screens/src/form/form.component.spec.ts:FormComponent"
implementation:
  - screens/src/form/form.component.html
  - screens/src/form/form.component.scss
scope:
  - screens/src/form
  - src/lib/form
---

# A repeat field shows each row as one card

`app-form` must show a `repeat` field (spec 002255) as one `app-section` of the kit. The heading of the section must be the label of the field, with the required mark of the section when the field is required. A field with `hideLabel: true` must keep this heading for screen readers only (`hideHeading` of `app-section`), so the section shows no heading. The section must hold the rows as one list. Each row must be one card. The card must show the fields of the row with their labels, in the widths of the fields. The card must have a delete button at its end. The name of the button must be the text `form.removeRow` of the kit with the number of the row. Below the rows, the field must show `app-add-row` with the `addLabel` of the field. The delete button must be absent at `min` rows. The add row must be absent at `max` rows. A row must not have a closed state.

Reason: A row of loose input boxes does not show where a row ends. The heading of the kit section looks the same as the other headings of the page. One card per row shows it on each screen width. A table of a page section already has the heading of that section above it, so a second heading is noise; a screen reader still names the list. A row that is always open needs no extra press and no hidden state.

Test: Unit tests of `app-form`: the label of the field is the heading of an `app-section`, with `hideLabel` the heading is visually hidden and still in the accessibility tree, each row is one card with its delete button, the add row adds a row, the delete button is absent at `min` rows, the add row is absent at `max` rows, and the jest-axe test.
