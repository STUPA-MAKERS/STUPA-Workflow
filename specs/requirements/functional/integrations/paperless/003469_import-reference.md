---
id: "003469"
title: An imported version names its Paperless document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_scan_becomes_a_version_and_gets_the_done_tag"
  - "frontend/src/app/pages/documents/document-detail.component.spec.ts:DocumentDetailComponent"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/document_pages/router.py
  - frontend/src/app/pages/documents/document-detail.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# An imported version names its Paperless document

A version from the import (spec 003463) must store the ID of its Paperless document. The list of versions in the tab `Dokumente` (spec 003313) must show a link to the document in Paperless, with the address for links (spec 002844). The platform must also link the document to the Paperless document with the link kind `paperless` (spec 002763).

Reason: A person must find the paper in the archive from its version. The link shows the relation also in `Verknüpft`, in the graph and in the search.

Test: An integration test imports a scan and reads the Paperless ID at the new version and one link of the kind `paperless` at the document. A frontend test shows the link in the version row.
