---
id: "002516"
title: A final protocol is filed in Paperless
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-09
scope:
  - backend/app/
  - frontend/src/app/
---

# A final protocol is filed in Paperless

When a protocol becomes final, the platform must file the current version of its document `internal` and the current version of its document `public` (spec 003352) in Paperless, as two Paperless documents. It must file both for each Gremium.

Reason: Each file that the platform generates belongs in the archive, without an action of a person.

Test: A unit test finalizes a protocol and expects one job for each of the two documents.
