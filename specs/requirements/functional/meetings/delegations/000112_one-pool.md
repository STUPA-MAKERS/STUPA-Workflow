---
id: "000112"
title: The substitute pool is the only substitute rule
kind: functional
status: replaced
replaced_by:
  - "003524"
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/gremien/pool.py
scope:
  - backend/app/modules/delegations
  - frontend/src/app/features/meetings
---

# The substitute pool is the only substitute rule

Each Gremium must have one substitute pool. There must be no faculty substitute groups.
