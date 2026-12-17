---
id: "003574"
title: A team is visible to the holders of team.view and to org.admin.team.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A team is visible to the holders of team.view and to org.admin.team.manage

A person may read a team when the person holds `team.view` in the team (spec 003706) or has `org.admin.team.manage`. Each other person must get 404 for the team and for each of its pages. A person with `team.view` in a role of the root team reads each team (spec 003538). Each active account reads the root team (spec 003540). A feature of the team needs its own permission: `team.view` must not give the read of the meetings or of the board.

Reason: A team works in its own room. The read comes from a permission like each other right, so a team decides which of its roles read it, and the organisation decides who reads all teams.

Test: An integration test reads a team with a role of the team that holds `team.view`, with a role of the root team that holds it and with `org.admin.team.manage`. A stranger gets 404. A member whose role holds no `team.view` gets 404. An account without a membership reads the root team.
