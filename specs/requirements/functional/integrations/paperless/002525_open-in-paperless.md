---
id: "002525"
title: An element or a document with a filed document links to Paperless
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_the_entry_opens_the_document_only_with_the_permission"
  - "frontend/src/app/core/api/paperless.service.spec.ts:PaperlessService"
implementation:
  - backend/app/modules/paperless_filing/router.py
  - frontend/src/app/core/api/paperless.service.ts
scope:
  - frontend/src/app/
  - backend/app/
---

# An element or a document with a filed document links to Paperless

The detail page of a protocol, an Antrag and a Haushaltsplan must show the entry `In Paperless öffnen` when the element has a filed document. The detail of a document (spec 003345) must show the entry at each version that has a filed Paperless document. The entry must open the document in Paperless in a new tab. Only a person with `paperless.use` must see it.

Reason: The filed document and its element must point to each other (spec 002519). A document from a document form has no element, so its detail is the only place for the entry.

Test: A unit test of the detail page expects the entry with the permission and no entry without it. A unit test of the detail of a document expects the entry at the filed version only.
