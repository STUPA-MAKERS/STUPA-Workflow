---
id: "003523"
title: The guard roleIs checks any role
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

# The guard roleIs checks any role

The flow guard `roleIs` must take the id of a role of any team and must be true when the actor holds the role on the day of the transition. A key without a team must stay valid and must mean the role with this key of the root team. The flow editor must offer the roles of all teams, grouped by team.

Reason: A flow can then say "only the Vorsitz of this team approves" without a new guard.

Test: A unit test evaluates `roleIs` with the id of a role of a team for a holder and a person without it. A flow with a key of a role of the root team works as before.
