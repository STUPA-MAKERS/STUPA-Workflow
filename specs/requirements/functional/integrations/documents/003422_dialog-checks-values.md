---
id: "003422"
title: The dialog of a document form checks each value against the form language
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# The dialog of a document form checks each value against the form language

Before the dialog of a document form (spec 003343) sends its values, it must check each value against the limits of the schema of the form language (STUPA-MAKERS/templates). It must show each error at its field and must not send the values while a field has an error. The limits are:

| Value | Limit |
| --- | --- |
| A text value, a cell of a table, a total, a value of `sums` | At most 2000 characters. |
| `markdown` | At most 20000 characters. |
| The name of a signature field | At most 200 characters. |
| `boxes` | At most as many characters as the sum of its `groups`. |
| `iban` | A valid IBAN (check digits). |
| `bic` | 8 or 11 letters and digits. |
| `student-id` | 6 digits. |
| `amount` | The range of the schema. |

Before the check and before it sends a value, the dialog must remove each space from an `iban` and a `bic` and write their letters as capitals. The person sees no message for this change.

The backend must make the same checks and the same change when it builds `data` (spec 003344). For a value that fails a check, it must answer 422 with the path of the value, and the dialog must show the error at its field.

Reason: Today the dialog sends each value as it is, and only the document service refuses a wrong value with its own text. A check in the dialog shows the error at once and at the correct field. People copy an IBAN with spaces, so the platform cleans it and does not refuse it.

Test: A frontend unit test types a BIC of 9 characters and finds the error at the field and no request. It types `de89 3704 0044 0532 0130 00` as IBAN and finds `DE89370400440532013000` in the request. A backend unit test sends a `student-id` of 5 digits and gets 422 with its path.
