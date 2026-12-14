---
id: "003462"
title: An admin sets the interval and the batch size of the import
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_the_interval_and_the_batch_take_the_newest_first"
  - "frontend/src/app/pages/admin/paperless/paperless.component.spec.ts:PaperlessComponent"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/paperless/client.py
  - frontend/src/app/pages/admin/paperless
scope:
  - backend/app/
  - frontend/src/app/
---

# An admin sets the interval and the batch size of the import

The admin page `Paperless` must have the fields `Abstand (Minuten)` and `Dokumente je Lauf`. `Abstand (Minuten)` must start at 5 and accept 1 to 1440. `Dokumente je Lauf` must start at 20 and accept 1 to 500. The worker must check each minute if a run is due. A run is due when the last run started at least `Abstand (Minuten)` ago. One run must process at most `Dokumente je Lauf` documents. It must take the documents with the newest `added` date first. Only one run may be active at a time.

Reason: The first run can find thousands of documents. A limit keeps each run short. A new scan must not wait behind an old one, so the newest come first.

Test: An integration test sets the interval to 10 and the batch to 2. The stub has 3 documents. A run reads the 2 newest. A run after 5 minutes reads nothing. A run after 10 minutes reads the third.
