---
id: "002522"
title: The platform only reads from Paperless, except the marks of the scan import
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/unit/modules/paperless/test_client.py:test_each_request_carries_the_token_and_only_reads"
implementation:
  - backend/app/modules/paperless/client.py
scope:
  - backend/app/
---

# The platform only reads from Paperless, except the marks of the scan import

The platform must only read from Paperless. As the one exception, the scan import may add a tag and a note to a document (spec 003464). The platform must not upload, delete or otherwise change a document there. It must not create, change or delete a tag, a document type, a correspondent or a custom field there.

Reason: Paperless is an archive of its own. The platform shows links to its documents (spec 002763) and copies a document into a protocol text (spec 002528). The scan import must mark each scan that it processed, so its account needs the right to change documents and to add notes, and no more.

Test: A unit test of the client finds only requests with the method GET. The requests that add a tag or a note are the exception. A test of the import finds no POST to `/api/tags/`, no DELETE and no change of other fields.
