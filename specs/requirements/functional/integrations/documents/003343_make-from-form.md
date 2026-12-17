---
id: "003343"
title: The tab Dokumente makes a document from a document form
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# The tab Dokumente makes a document from a document form

A person with `org.document.manage` must be able to make a document in the tab Dokumente: choose one active document form (spec 003338), fill its dialog and store the PDF (spec 003306). The dialog must be an `app-form` of the kit (spec github.com/STUPA-MAKERS/ui-kit:002255). It must show the sections of the form with their titles and one field for each value, with the label of the form. It must show a table as a `repeat` field with one field for each column. It must show the body of a section `text` as text that the person cannot change. It must have no field for a correspondent (spec 003325). The person must not be able to add, remove or move a section or a row of `fields`. The dialog must offer no source: `from` of the document stays empty. A row of the kind `element` (spec 003425) is a value of the form and not a source (spec 003426, 003428). The dialog must check each value before it sends it (spec 003422, 003423, 003424). If the backend or the service answers 422, the dialog must show each error at the field of its `path`.

Reason: A form that shows no element of the platform has no other place, for example a cash form. Each other document starts at its element (spec 003335), so the tab must not be a second way to it.

Test: An e2e test chooses a form, finds no field for a source and none for a correspondent, fills two values and one row of a table, and sees the document in the list. A frontend unit test gives a 422 with the path of a value and finds the error at that field.
