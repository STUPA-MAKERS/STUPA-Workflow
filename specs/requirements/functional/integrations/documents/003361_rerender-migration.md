---
id: "003361"
title: A migration marks the documents of elements for a new render
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/document_store
---

# A migration marks the documents of elements for a new render

The migration of this change must set the mark `rerender` on each document that has `from` and whose current version is a generated one. It must not set the mark on a document without `from` or on a document whose current version is an upload. The migration must make no HTTP request and must not read the object storage.

Reason: The stored PDFs of elements have the look and the datasets of the fixed types that the service no longer has. The platform owns these PDFs, so it can make them again. A migration runs in the start of the stack, where the service can be away, so it only marks.

Test: A migration test with one document of an Antrag, one document from a document form and one document with an uploaded current version finds the mark only on the first. A unit test finds no import of the service client in the migration.
