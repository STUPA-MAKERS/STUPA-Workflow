---
id: "003559"
title: The flow editor offers the roles of all teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/pages/admin/flow
  - backend/app/modules/teams
---

# The flow editor offers the roles of all teams

For the guards `roleIs` and `applicantRoleIs`, the flow editor must offer the roles of all teams that are not archived, grouped by team. The editor must store the id of the chosen role.

Reason: The admin chooses a role by its team and its name and does not type an id.

Test: A UI test opens the guard builder, finds the roles of two teams below the names of the teams and stores the id of the chosen role.
