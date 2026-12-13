---
id: "003465"
title: An outage is retried at most five times
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_an_outage_counts_attempts_and_the_fifth_refuses"
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_later_run_takes_a_scan_after_the_outage"
implementation:
  - backend/worker/paperless_import.py
scope:
  - backend/app/
---

# An outage is retried at most five times

An outage is a failed connection to Paperless, the document service or the scanner (spec 000181), or an answer with a status of 500 or more. After an outage the platform must not mark the scan (spec 003464). It must count the attempt for the Paperless ID (spec 003467). A later run must try the scan again. After the fifth failed attempt, the platform must mark the scan with `Tag abgelehnt` and the note `import_failed: <cause>`. The cause must be `paperless`, `document_service` or `scanner`.

Reason: An outage must not refuse a true scan. A file that always fails must not take a place in each run for ever.

Test: An integration test lets the read stub answer 503. Four runs add no tag and count 4 attempts. A fifth run adds `Tag abgelehnt` with the note `import_failed: document_service`. A second scan of the same test gets a good answer on the third run and becomes a version.
