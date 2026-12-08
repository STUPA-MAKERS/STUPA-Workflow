---
id: "003300"
title: Documents have a feature switch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Documents have a feature switch

Documents must have a switch under /admin/features (`documents`), as each feature has (spec 000176). While it is off, the routes under `/api/documents` must answer 404 `feature_disabled`, and the platform must show no element of the documents (the tab of (spec 003313), the admin page of (spec 003310), the link kind of (spec 003303)). The stored documents and their links must stay and must show again when the switch goes on.

Reason: Each integration is optional.

Test: An integration test switches `documents` off and gets `feature_disabled` from `GET /api/documents`. It switches the feature on and reads the stored document again.
