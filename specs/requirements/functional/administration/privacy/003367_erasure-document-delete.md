---
id: "003367"
title: A person with org.privacy.erase deletes a document that an erasure names
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/document_store
  - frontend/src/app/
---

# A person with org.privacy.erase deletes a document that an erasure names

A person with `org.privacy.erase` (spec 003584) must be able to delete a document that the list of an erasure names (spec 003358), with an action in that list. The platform must accept this delete only for a document whose `from` is an anonymized Antrag. The delete must delete the document, each version, each stored PDF and each link of the document. For each other document with `from`, the route must answer 409 `document_of_element`. The person must not need `org.document.manage` or a read right for the document.

Reason: The erasure keeps the documents (spec 003358), so a person must be able to delete the personal data in them. The right for an erasure is `org.privacy.erase`. Outside an erasure, the document of an element stays a record that nobody deletes by hand (spec 003359).

Test: An integration test anonymizes an Antrag with a document. A person with only `org.privacy.erase` deletes the document from the list and finds no row and no object of it. The same person gets `document_of_element` for the document of an Antrag that is not anonymized and for the document of a protocol.
