---
id: "003468"
title: A scan with the bytes of an existing version adds no version
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_the_bytes_of_an_existing_version_add_no_version"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/document_store/service.py
scope:
  - backend/app/
---

# A scan with the bytes of an existing version adds no version

The downloaded file (spec 003463) can have the SHA-256 of the file of a version of a document. Then the platform must add no version. It must mark the scan with `Tag übernommen` (spec 003464), record it as `accepted` (spec 003467) and link the Paperless document to that document (spec 003469).

Reason: A person often uploads a scan by hand, and the same file also comes into Paperless. A second version with the same bytes tells nothing new.

Test: An integration test uploads a scan by hand, then imports a Paperless document with the same bytes. It reads one uploaded version, the tag `Tag übernommen` at the stub and a link to the Paperless document.
