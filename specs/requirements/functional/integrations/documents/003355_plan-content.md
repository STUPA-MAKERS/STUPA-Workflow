---
id: "003355"
title: The document of a Haushaltsplan is built from the plan
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/budget
---

# The document of a Haushaltsplan is built from the plan

The document of a version of a Haushaltsplan must be a dataset of the format `form`. `data.sections` must hold these parts in this sequence:

1. One section `fields` with the head values of the plan.
2. For each side of the plan: one section `table`. Its columns are the columns of the sheet of the plan (spec 000875), at most 8. A text column for a note is not a column: its text is the `note` of the name cell. A group row has the style `group`, a sum row has the style `total`, and a line below a group has an `indent`.
3. One section `sums` with each balance row of the plan.

Each amount must be the text that the sheet shows. `data` must not hold the day of the export.

Reason: The plan configuration already defines the lines and the columns, so the paper and the XLSX file show the same figures. Without the day of the export, two exports of one version have equal content and make one version (spec 003333).

Test: A backend unit test builds `data` of a plan with two sides, a note column and a balance row. It finds two tables without a note column, the note at the name cell and one section `sums`. Two builds on different days give equal `data`. The result matches the schema of the form language.
