---
id: "003423"
title: A text value of a document form can have a format
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
  - frontend/src/app/pages/admin/documents
---

# A text value of a document form can have a format

In the editor of a document form (spec 003340), an admin must be able to set an optional format for a row of `fields` with the value kind text, for a column of a table and for a row of `sums`. The format must be one of these:

| Format | A value matches when it is |
| --- | --- |
| `email` | An e-mail address. |
| `url` | A web address with `http://` or `https://`. |
| `number` | A whole or a decimal number, with an optional sign and a point or a comma. |
| `phone` | Digits, `+`, space, `/`, `-`, `(` and `)` only, with at least 5 digits. |
| `pattern` | A match of the regular expression that the admin sets, for the whole value. |

With the format `pattern`, the admin must set the regular expression and the error text. The platform must refuse a regular expression that does not compile. The check of a pattern must follow its limits (spec 000287). The error text of the other formats must be a text of the text catalog.

When the backend builds `data` (spec 003344), a filled value of a row of `fields` or a cell of a table with the format `email` must be a text with a link of the form language (rule 000074 and 000055 of STUPA-MAKERS/templates): the text as typed and the link `mailto:` with the address. A filled value with the format `phone` must be such an object with the link `tel:` with the number without the characters other than digits and a leading `+`. A filled value with the format `url` must be such an object with the value as its link. An empty value stays `null`. A value of `sums` stays a text, because the form language has no link there.

The dialog (spec 003343) and the backend must check the format of a value only when the value is not empty. The dialog must show the error text at the field. The backend must answer 422 with the path of the value.

Reason: A link lets a reader open the address, write the mail or call the number from the PDF. Each paper form has its own data, for example a phone number. The platform cannot know the meaning of a label, so the admin sets the format. Four formats cover the frequent cases without a regular expression, and a pattern covers the other ones.

Test: A frontend unit test sets the format `phone` on a row and types `dsfsadf`: it finds the error at the field. It types `07121 271-0` and finds no error. A backend unit test builds `data` with `07121 271-0` in a row with the format `phone` and finds the link `tel:071212710`. It stores a form with each format and gets 422 for a pattern `(a+)+$`. An integration test sends a value that does not match a pattern and gets 422 with the path of the value.
