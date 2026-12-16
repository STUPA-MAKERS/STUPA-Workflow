---
id: "002402"
title: The two public pages of a team link each other
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
scope:
  - frontend/src/app/features/public-protocols
---

# The two public pages of a team link each other

The protocols page of a team must link the decisions page of the same team, and the decisions page must link the protocols page. The crumb trail must name the team: "Start › Protokolle › <Team>". The page of one protocol must link the protocols page of its team.

Reason: A reader who switches between protocols and decisions stays in one team.

Test: A frontend unit test finds the link to `/decisions?team=<id>` on `/protocols?team=<id>` and the link back.
