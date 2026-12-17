---
id: "000461"
title: External delegates need a team switch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/delegations/service.py
scope:
  - backend/app/modules/delegations
  - backend/app/modules/teams/models.py
---

# External delegates need a team switch

A delegate who is neither a member nor in the substitute pool must get 403, unless the team has `delegationAllowExternal`.
