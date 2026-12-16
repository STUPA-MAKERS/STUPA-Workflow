---
id: "000127"
title: The applicant sees the team as actor
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/applications/service/service_base.py
  - backend/app/modules/applications/service/reads.py
  - frontend/src/app/features/apply/status-timeline.component.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# The applicant sees the team as actor

The applicant must see the team as the actor of a step, not a member name. The status page must show the versions with metadata only. A mention in a comment must work only in internal comments.
