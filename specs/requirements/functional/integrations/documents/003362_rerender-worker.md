---
id: "003362"
title: The worker renders each marked document again
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/worker
  - backend/app/modules/document_store
---

# The worker renders each marked document again

A cron job of the worker must take the documents with the mark `rerender` (spec 003361), at most 20 in one run. For each one it must build the dataset from the element as the action does (spec 003335) and render it (spec 003306). The new PDF must become a new version without a person, and each earlier version must stay (spec 003309). The rule of (spec 003333) must not apply to this render. After the render, the job must remove the mark. If the render fails, the mark must stay for the next run. If the element does not exist, the job must remove the mark and render nothing. The job must send no mail and must not change the state of a protocol.

Reason: The render of each old document needs the service and time, so it runs outside the migration and in small steps. The platform sent the old PDF of a protocol by mail, so this PDF stays as an earlier version.

Test: An integration test marks the documents of a final protocol and runs the job with a stub service. It reads two versions for each document, no mark, the state `final` and no new mail. With a stub that fails, the mark stays and no version is new.
