---
id: "003428"
title: A document links each element that its form names
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# A document links each element that its form names

When a person makes a document from a document form (spec 003343), the platform must link the document with each element that the person chose in a row of the kind `element` (spec 003425). It must make the link as the person, with the rules of the links of the platform (spec 001400). If the link exists, it must make no second link. The link is not the element of the document (spec 003303): `from` of the document stays empty.

Reason: The element shows each document that names it, and the document shows the element. The link follows the rules of each other link, so a person can remove it.

Test: An integration test makes a document with a chosen Antrag and finds the link in the links of the Antrag and of the document. It makes a second document with the same Antrag and finds one link for each document.
