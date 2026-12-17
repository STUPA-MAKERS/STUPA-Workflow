---
id: "003359"
title: A person with org.document.manage deletes a document without an element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# A person with org.document.manage deletes a document without an element

A person with `org.document.manage` must be able to delete a document without `from`. The delete must delete the document, each version, each stored PDF and each link of the document. `DELETE /api/documents/<id>` must answer 409 `document_of_element` for a document with `from`. The detail must show no delete action for such a document.

Reason: A person types a document form, so errors occur, and a person must be able to delete them. The document of an element is a record that its element owns (spec 003364). A person deletes such a record only after an erasure, with a different right and in a different place (spec 003367).

Test: An integration test deletes a document from a document form and finds no row and no object of it. It gets `document_of_element` for the document of a protocol.
