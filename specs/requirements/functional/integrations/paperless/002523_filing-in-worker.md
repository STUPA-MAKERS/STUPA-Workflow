---
id: "002523"
title: Filing runs in the worker and never blocks an action
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-23
tests:
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_a_job_fails_after_eight_tries_and_starts_again"
  - "backend/tests/unit/modules/paperless/test_rules.py:test_the_wait_between_two_tries_doubles"
  - "backend/tests/unit/modules/paperless/test_queue.py:test_a_broken_queue_does_not_fail_the_action"
implementation:
  - backend/worker/paperless.py
  - backend/app/modules/paperless/queue.py
  - backend/app/modules/paperless_filing/runner.py
  - backend/app/modules/paperless/filings.py
scope:
  - backend/app/
---

# Filing runs in the worker and never blocks an action

The platform must file a document in a job of the worker. The action that causes the filing must end before the job runs and must not fail when Paperless fails. The job must try again after a failure, at most 8 times.

Reason: An outage of Paperless must not stop the finalization of a protocol or a decision (spec 000176).

Test: A unit test finalizes a protocol while the client raises an error and expects the protocol final.
