---
id: "003901"
title: The privacy page lists the documents that erasures keep
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/privacy
  - frontend/src/app/pages/admin/privacy
---

# The privacy page lists the documents that erasures keep

The privacy page must always show the section "Behaltene Dokumente". The section must list each document with `from` = an anonymized Antrag. It must also list each document without an element that an erased person made (spec 003358). Each row must show the number, the title and the count of the versions of its document. The list must come from the current data, so it also names the documents of an anonymization by the retention job and of the erasure of an address. A row of the document of an anonymized Antrag must have the action "Löschen" (spec 003367). A row of the document of an erased person must only open the document. When no document is in the list, the section must show its empty state.

Reason: An anonymization by the retention job has no admin who sees its answer. A list that stays tells the admin where the personal data still is, until a person decides on each document.

Test: An integration test anonymizes an Antrag with a document and runs the erasure of a person who made an upload. A person with `privacy.manage` reads the list and finds both documents. After the delete of the Antrag document, the list names only the upload.
