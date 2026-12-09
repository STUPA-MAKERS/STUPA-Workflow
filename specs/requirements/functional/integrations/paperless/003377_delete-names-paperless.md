---
id: "003377"
title: The delete of a document names its Paperless documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The delete of a document names its Paperless documents

When a person deletes a document that has a filed version (spec 003359, 003367), the dialog of the delete must show each Paperless document of the document with its number and its link before the delete. The platform must not delete or change these Paperless documents (spec 002522).

Reason: The copy in the archive stays after the delete. The person must know where it is, because a document can have a retention duty.

Test: A frontend unit test opens the delete of a filed document and finds the Paperless number in the dialog. An integration test deletes the document and expects no call to Paperless.
