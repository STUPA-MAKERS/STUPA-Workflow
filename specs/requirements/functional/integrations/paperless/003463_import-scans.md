---
id: "003463"
title: The platform imports the scans that carry the import tag
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_scan_becomes_a_version_and_gets_the_done_tag"
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_scan_without_d_makes_a_new_document"
  - "backend/tests/unit/modules/paperless/test_client.py:test_the_scan_import_reads_with_get_and_marks_only_with_tag_and_note"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/document_store/service.py
scope:
  - backend/app/
---

# The platform imports the scans that carry the import tag

Each run (spec 003462) must ask Paperless for the documents that have the tag `Tag zu übernehmen` and have neither `Tag übernommen` nor `Tag abgelehnt` (spec 003461). The platform must skip each document whose Paperless ID it already processed (spec 003467). For each other document it must download the original file from `/api/documents/<id>/download/?original=true`. It must treat the file as an upload (spec 003307). The scan (spec 000181), the read of the document service, the match and the refusals (spec 003330, 003373) apply. A file without `d` must become a new document (spec 003366). The custom fields of Paperless must not change the result.

Reason: A signed paper comes back through the scanner, the mail or the cloud into Paperless, and nobody uploads it by hand. The upload path holds all checks, so the import must use the same path. The custom fields are only a hint of Paperless.

Test: An integration test has a stub document with the tag. The read answer has the source `markers` and `metadata` with the type, the revision, the UUID of a document and the version 1. A run makes a second version of that document. A stub document without `d` that names a document form makes a new document.
