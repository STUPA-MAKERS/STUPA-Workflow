---
id: "002522"
title: The platform only reads from Paperless
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "backend/tests/unit/modules/paperless/test_client.py:test_each_request_carries_the_token_and_none_deletes"
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_a_protocol_that_is_final_again_replaces_its_documents"
implementation:
  - backend/app/modules/paperless/client.py
scope:
  - backend/app/
---

# The platform only reads from Paperless

The platform must only read from Paperless. It must not upload, change or delete a document there. It must not create or change a tag, a document type, a correspondent or a custom field there.

Reason: Paperless is an archive of its own. The platform shows links to its documents (spec 002763) and copies a document into a protocol text (spec 002528), so the account of the platform needs only the right to read.

Test: A unit test of the client finds only requests with the method GET.
