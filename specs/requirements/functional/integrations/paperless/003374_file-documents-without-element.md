---
id: "003374"
title: A document without an element is filed in Paperless
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A document without an element is filed in Paperless

While the switch `Dokumente ablegen` (spec 002512) is on, the platform must file each version that becomes the current version of a document without `from` (spec 003343, 003366). This applies to a generated version and to an uploaded version. The upload of a scan of an empty form (spec 003366) makes a document of this kind, so its first version must be filed too.

Reason: Each document of the platform belongs in the archive, without an action of a person (spec 002516). A document from a document form has no element, so it needs its own switch.

Test: An integration test makes a document from a document form and uploads a scan of it. It expects two jobs. A second test uploads a scan of an empty form and expects one job. With the switch off, it expects no job.
