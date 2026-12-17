---
id: "000230"
title: Actor gates apply only to manual transitions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/shared/guards.py
scope:
  - backend/app/modules/flow
  - backend/app/shared/guards.py
  - backend/app/shared/config_schemas.py
---

# Actor gates apply only to manual transitions

`roleIs`, `isInTeam`, `actorIsApplicant` and `isInVoteTeam` check the person who fires a transition. An automatic transition must not use them. An automatic run sees no actor, so such a gate cannot pass.
