---
id: "003365"
title: The tab Dokumente prints a document form empty
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# The tab Dokumente prints a document form empty

A person with `document.manage` must be able to print an active document form (spec 003338) empty in the tab Dokumente. The platform must build `data` as (spec 003344) builds it for a dialog without a typed value, and without `date`. The dataset must have the ID of the form in `type`, its edition in `version`, `uri` = `<PUBLIC_BASE_URL>/documents` and `correspondent` = `null`. Its `metadata` must have `t` = the Type UUID of the form, `r` = the UUID of its newest revision and no `d` (spec 003328). The platform must sign the dataset as each other dataset (spec 003306). It must answer the PDF and must store no document and no version.

Reason: People fill some papers by hand: a person copies one print, and many persons fill the copies. Such a print is no document yet, so its symbol names its form and its revision and no document. An upload without `d` is the scan of such a print (spec 003366).

Test: An integration test with a stub service prints a form empty. The sent dataset has the ID and the edition of the form and `null` for each value. Its `metadata` has the Type UUID of the form, the UUID of its newest revision and no `d`. No document and no version is new.
