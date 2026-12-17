---
id: "003344"
title: A typed value becomes a value of the form language
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
---

# A typed value becomes a value of the form language

The platform must build `data` of a document from a document form in the sequence of the form, with the labels of the form. It must write each typed value in this form:

| Part | Typed | Empty |
| --- | --- | --- |
| A text value | The text. | `null`. |
| `boxes`, `date`, `iban`, `bic`, `student-id` | The object of the kind with the text as its `value`. A date is `YYYY-MM-DD`. | The object with `value` = `null`. |
| `amount` | The object with the whole number of cents. | The object with `value` = `null`. |
| `choice` | The object with the list of the chosen options. | The object with `value` = `null`. |
| `markdown` | The object with the text. | `null`. |
| `element` | The object of a value with a link: the number and the title of the element, and its address (spec 003427). | `null`. |
| A cell of a table, the total of a table, a value of `sums` | The text. | `null`. |
| The name of a signature field | The text. | `null`. |

After the typed rows of a table, the platform must add the configured number of rows with `null` in each cell. `data.date` must be the day on which the person makes the document. The platform must not calculate a value and must not fill a value from its own data, except the number, the title and the address of a chosen element (spec 003427) and the name of a signature field that names a role (spec 003341), which the person can change.

Reason: The value `null` is an area for handwriting and a form field of the PDF (rule 000058 and 000068 of STUPA-MAKERS/templates). Thus one form serves a paper that a person fills by hand and a paper that the person fills in the dialog. The platform does nothing dynamic with a form.

Test: A backend unit test builds `data` from a form with one value of each kind, each one time typed and one time empty. It compares the result with the table. It reads 2 rows with `null` cells after one typed row of a table with 2 empty rows. The result matches the schema of the form language.
