---
id: "003340"
title: A document form has the sections and values of the form language
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# A document form has the sections and values of the form language

In the editor of a document form, an admin must be able to add, change, move and remove sections. A section must be one of the four kinds of the form language, with an optional title:

| Kind | The admin sets |
| --- | --- |
| `fields` (rule 000054 of STUPA-MAKERS/templates) | The rows. Each row has a label and a value kind. |
| `table` (rule 000055) | 1 to 8 columns, each with a label, a side and an optional width. An optional label of a total. The number of empty rows for handwriting. |
| `sums` (rule 000056) | The rows. Each row has a label and a style. |
| `text` (rule 000057) | The body in Markdown. |

The value kind of a row of `fields` must be one of these: text, `boxes` with its groups and marks (rule 000059), `date`, `iban`, `bic`, `student-id`, `amount` (rule 000060), `choice` with 1 to 8 different options (rule 000069), `markdown` (rule 000070), `element` with its kinds (spec 003425). A row of `fields` can be required (spec 003424). A row of `fields` with the value kind text, a column of a table and a row of `sums` can have a format (spec 003423). The platform must make the key of each column from its place. The platform must refuse a definition that the schema of the form language refuses.

Reason: The paper forms of a student government have data fields, tables of receipts and sums. With each part of the form language, an admin builds them without a change of the platform. A body of a section `text` is the place for each fixed text of a form.

Test: A backend unit test stores a form with one section of each kind and each value kind. It gets 422 for a table with 9 columns and for a choice with two equal options. An e2e test adds a section `fields` with two rows in the editor and reads them again.
