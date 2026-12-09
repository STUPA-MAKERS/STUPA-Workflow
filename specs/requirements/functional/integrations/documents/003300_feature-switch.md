---
id: "003300"
title: Documents have a feature switch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Documents have a feature switch

Documents must have a switch under /admin/features (`documents`), as each feature has (spec 000176). While it is off, the routes under `/api/documents` and the routes of the document forms (spec 003338) must answer 404 `feature_disabled`. The platform must then show no part of the feature: the tab Dokumente and its entry in the navigation (spec 003313), the document forms of the admin page (spec 003338) and the link kind `document` (spec 003360). The switch must not change a PDF action of an element (spec 003335) or an assignment (spec 003311, 003348, 003354). The stored documents and their links must stay. They must show again when the switch goes on. While the documents are not configured (spec 003299), the switch must be locked with a text that names the missing configuration.

Reason: A student government that keeps no forms in the platform must not see a tab that it does not use. The PDF of a protocol is a core function and must not depend on this switch.

Test: An integration test switches `documents` off and gets `feature_disabled` from `GET /api/documents`. It then finalizes a protocol and reads its PDF. It switches the feature on and reads the stored document again.
