---
id: "003470"
title: An imported version has the origin paperless
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_scan_becomes_a_version_and_gets_the_done_tag"
  - "frontend/src/app/pages/documents/document-detail.component.spec.ts:DocumentDetailComponent"
implementation:
  - backend/app/modules/document_store/service.py
  - frontend/src/app/pages/documents/documents.util.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# An imported version has the origin paperless

A version from the import (spec 003463) must have the origin `paperless`. The origin must be a third value beside `generated` and `uploaded` (spec 003309). Each rule for an uploaded version must also apply to a version with the origin `paperless`, except the origin and the actor (spec 003471). The list of versions must show the origin.

Reason: A person must see that the platform took the scan from the archive and that no person uploaded it.

Test: An integration test imports a scan and reads the origin `paperless`, the signature `absent` and the revision of the matched version.
