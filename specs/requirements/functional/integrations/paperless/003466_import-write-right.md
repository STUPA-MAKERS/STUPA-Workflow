---
id: "003466"
title: A run stops when the account cannot write the marks
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_run_without_the_write_right_imports_nothing"
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_a_refused_mark_stops_the_run_and_a_later_run_marks_it"
  - "backend/tests/unit/modules/paperless/test_client.py:test_an_account_without_the_write_rights_cannot_write"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/paperless/client.py
scope:
  - backend/app/
---

# A run stops when the account cannot write the marks

Before a run takes a document, the platform must check that the account of the token may change documents and add notes in Paperless. If it may not, the run must process no document. It must store the error `paperless_no_write_right` (spec 003473). If Paperless refuses a mark with 401 or 403, the run must stop at once. It must store the same error. The scan of that document must stay without a mark and must count no attempt.

Reason: An account that only reads would import each scan again and again without a sign in Paperless.

Test: An integration test gives the stub an account without the right to change documents. A run makes no version and stores `paperless_no_write_right`.
