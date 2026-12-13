---
id: "003467"
title: The platform records each processed Paperless document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_processed_document_is_never_read_again"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/paperless/models.py
scope:
  - backend/app/
---

# The platform records each processed Paperless document

The platform must store the ID of each Paperless document that the import (spec 003463) reads. The record must hold the result `accepted`, `refused` or `pending`, the count of attempts (spec 003465), the time and the code of a refusal. The platform must store the record before it adds the mark (spec 003464). It must not import a Paperless ID with the result `accepted` or `refused` again, also when a person removes the mark in Paperless.

Reason: A crash between the import and the mark must not make a second version. A removed tag must not start a second import.

Test: An integration test imports a scan, removes the tag `Tag übernommen` in the stub and runs again. It finds one version and no second read of the file.
