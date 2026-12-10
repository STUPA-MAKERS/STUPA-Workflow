---
id: "003424"
title: A row of a document form can be required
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

# A row of a document form can be required

In the editor of a document form (spec 003340), an admin must be able to mark a row of `fields` as required. A row is not required when the admin does not mark it.

When a person makes a document in the dialog (spec 003343), the dialog must show a required row as a required field, and it must not send the values while a required row is empty. The backend must answer 422 with the path of the value for an empty required row.

The print for filling by hand (spec 003365) must ignore the mark: it must print an empty required row as an area for handwriting.

Reason: The value `null` is an area for handwriting (spec 003344), so an empty row is correct on a paper that a person fills by hand. A document made in the dialog is complete only when the important rows have a value, and only the admin knows which rows these are.

Test: A frontend unit test leaves a required row empty and finds the error at the field and no request. An integration test sends an empty required row and gets 422. A frontend unit test prints a form with an empty required row for filling by hand and finds no error.
