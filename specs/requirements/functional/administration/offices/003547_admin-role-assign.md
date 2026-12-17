---
id: "003547"
title: Only admin.roles assigns a role with an admin permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
---

# Only admin.roles assigns a role with an admin permission

A role with the source `manual` that holds at least one permission whose key starts with `admin.` must be assigned only by a person with `admin.roles`. An add, a change or a removal of a membership of such a role by a different person must get 403, also with `admin.offices`.

Reason: A person with `admin.offices` could give a friend a role with `admin.roles`, and the friend could then change each role. The persons who control the roles must also control who gets admin rights.

Test: An integration test gives a manual role the permission `admin.site`. A person with only `admin.offices` gets 403 for a membership of it. A person with `admin.roles` gets 201.
