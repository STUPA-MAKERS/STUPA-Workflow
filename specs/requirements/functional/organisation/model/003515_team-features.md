---
id: "003515"
title: A team switches its features on and off
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A team switches its features on and off

Each team must have the features `meetings`, `substitutes`, `board`, `info` and `calendar`, each on or off. `meetings` must give the meetings, the votes, the quorum, the attendance and the protocols of the team. `substitutes` must need `meetings` (422 without it). A new team must have `board` and `info` on and the others off. A page, a tab, an action and an API route of a feature must be there only when the feature is on; a route of a feature that is off must answer 404.

Reason: The features make a Gremium: a team with `meetings` on acts like a Gremium today. Each team shows only what it uses.

Test: An integration test switches `meetings` off and gets 404 on the meetings of the team. `substitutes` without `meetings` gets 422. A UI test finds no tab Sitzungen on a team without `meetings`.
