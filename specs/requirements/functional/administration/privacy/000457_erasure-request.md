---
id: "000457"
title: An applicant can request the erasure of an Antrag
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/privacy/router.py
  - backend/app/modules/privacy/service.py
  - backend/app/modules/applications/router.py
scope:
  - backend/app/modules/applications/router.py
  - backend/app/modules/privacy
---

# An applicant can request the erasure of an Antrag

`POST /applications/{id}/erasure-request` must create an `open` request. Only `org.privacy.erase` (spec 003584) must execute or reject it. Each step must mail the applicant after the commit.
