---
id: "003471"
title: The import acts as the system and writes the audit log
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_scan_becomes_a_version_and_gets_the_done_tag"
implementation:
  - backend/worker/paperless_import.py
scope:
  - backend/app/
---

# The import acts as the system and writes the audit log

The import (spec 003463) must act as the system and not as a person. It must not need a person with `org.document.manage`. The platform must write one entry to the audit log for each accepted and each refused scan. The entry must hold the Paperless ID, the document and the code of a refusal.

Reason: An admin turns the import on, so the switch gives the right. No account of a person should act for the automatic job. The audit log must show each change of a document.

Test: An integration test imports one scan that matches and one that it refuses. It reads two audit entries with the system as actor and the Paperless IDs.
