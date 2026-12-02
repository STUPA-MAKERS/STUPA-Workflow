---
id: "003253"
title: Nextcloud has a feature switch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/site_config/features.py
  - backend/app/feature_routes.py
  - frontend/src/app/core/features/feature.service.ts
  - frontend/src/app/pages/admin/features/features.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# Nextcloud has a feature switch

Nextcloud must have a switch under /admin/features (`nextcloud`). The switch must be on until an admin switches it off, as each feature is. While it is off, the platform must not call a Nextcloud: the routes under `/api/nextcloud` must answer 404 `feature_disabled`, and the platform must show no element of the integration (the account page of (spec 003254), the link kind of (spec 003256)). The linked accounts and the stored links must stay and must show again when the switch goes on.

Reason: Each integration is optional and has its own switch (spec 000176).

Test: An integration test switches `nextcloud` off and gets `feature_disabled` from the link search. It switches the feature on and reads the stored link again.
