---
id: "003365"
title: The tab Dokumente prints a document form for filling by hand
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/document_store/service.py
  - backend/app/modules/document_pages/router.py
  - frontend/src/app/pages/documents/document-form.component.ts
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# The tab Dokumente prints a document form for filling by hand

A person with `org.document.manage` must be able to print an active document form (spec 003338) for filling by hand in the tab Dokumente. The platform must build `data` from the values that the person typed in the dialog, as (spec 003344) builds it, and without `date`. A value that the person did not type must stay empty, so a person can write it by hand. The person can type no value, some values or each value. The dataset must have the ID of the form in `type`, its edition in `version`, `uri` = `<PUBLIC_BASE_URL>/documents` and `correspondent` = `null`. Its `metadata` must have `t` = the Type UUID of the form, `r` = the UUID of its newest revision and no `d` (spec 003328). The platform must sign the dataset as each other dataset (spec 003306). It must answer the PDF. It must store no document, no version and no typed value.

Reason: People fill some papers by hand: a person copies one print, and many persons fill the copies. A person can type the values that each copy has in common before the print. Such a print is no document yet, so its symbol names its form and its revision and no document. An upload without `d` is the scan of such a print (spec 003366). The platform does not know the typed values of such a print. The examination of its scan (spec 003384) uses the empty print, so it can show a typed value as a field with handwriting.

Test: An integration test with a stub service prints a form with one typed value. The sent dataset has the ID and the edition of the form, the typed value and `null` for each other value. Its `metadata` has the Type UUID of the form, the UUID of its newest revision and no `d`. No document and no version is new, and no table holds the typed value. A second test prints the form without a typed value and finds `null` for each value.
