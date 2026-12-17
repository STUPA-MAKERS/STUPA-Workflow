---
id: "003530"
title: The parent of a team only orders the list of teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "003062"
  - "003064"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The parent of a team only orders the list of teams

Each team other than the root team can have one parent team, and a child team can have child teams. The parent must only order the list of teams. A member or a role of a parent must give nothing in a child. A member or a role of a child must give nothing in the parent. A team must not be its own parent or ancestor (422). Only a person with `org.admin.team.manage` must be able to change the parent of a team that exists.

Reason: A Gremium splits its work into Referate and working groups, and the tree shows where a team belongs. A Referat can hold persons who are not members of the Gremium, so the tree must not give rights.

Test: An integration test makes a team with a parent and finds no permission of the parent in the child, and none of the child in the parent. A cycle of parents gets 422.
