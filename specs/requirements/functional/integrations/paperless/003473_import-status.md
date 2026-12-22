---
id: "003473"
title: The admin page shows the state of the import
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_the_admin_page_shows_the_run_and_the_refusals"
  - "frontend/src/app/pages/admin/paperless/paperless.component.spec.ts:PaperlessComponent"
implementation:
  - backend/app/modules/paperless/router.py
  - frontend/src/app/pages/admin/paperless
scope:
  - backend/app/
  - frontend/src/app/
---

# The admin page shows the state of the import

The admin page `Paperless` must show the last run of the import (spec 003463). It must show the time, the counts of accepted and of refused scans and the code of the last error. The page "Abgelehnte Scans" (spec 003912) must list the last 20 refused scans, newest first. Each row must show the Paperless ID, a link to the document in Paperless (spec 002844), the time and the code. The platform must not send a mail about the import.

Reason: An admin must see if the import works and which scans it refused, without a search in Paperless.

Test: An integration test runs the import with one accepted and one refused scan. It reads the run with the counts 1 and 1 and one row in the list of refusals.
