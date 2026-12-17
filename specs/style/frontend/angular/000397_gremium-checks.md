---
id: "000397"
title: Team rights come from the team API
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/core/auth/auth.service.ts
scope:
  - frontend/src/app/
---

# Team rights come from the team API

A team right must be checked with `auth.canInTeam` or `auth.canInAnyTeam`, or with the server flags of the object. `auth.can` never sees a team right.
