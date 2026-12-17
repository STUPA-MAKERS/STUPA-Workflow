---
id: "003510"
title: The API answers the memberships and the holders of a role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/admin
  - mcp/
---

# The API answers the memberships and the holders of a role

The API must answer the holders of a role on a date with `GET /api/roles/{id}/holders?date=`, through the holder query (spec 003706). Without a date, it must answer the holders of today. The API must answer the memberships of a role with the history with `GET /api/roles/{id}/memberships`. A person who may read the team of the role (spec 003574) must be able to read the holders of today. Only a person with `team.role.manage` in the team of the role, `org.admin.role.manage` or `org.admin.office.assign` must be able to read the memberships and the holders of a date before today (403).

Reason: The members of a team know who holds its roles today. The history of a person in a role is personal data, so only the persons who manage the roles read it.

Test: An integration test reads the holders of today as a member of the team. The same person gets 403 for a date before today and for the memberships. A person with `org.admin.office.assign` reads both. A person who may not read the team gets 404.
