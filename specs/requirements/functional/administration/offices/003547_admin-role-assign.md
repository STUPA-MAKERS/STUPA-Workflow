---
id: "003547"
title: Only org.admin.role.manage assigns a role with an admin permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
---

# Only org.admin.role.manage assigns a role with an admin permission

A role with the source `manual` that holds at least one permission whose key starts with `org.admin.` must be assigned only by a person with `org.admin.role.manage`. An add, a change or a removal of a membership of such a role by a different person must get 403, also with `org.admin.office.assign`.

Reason: A person with `org.admin.office.assign` could give a friend a role with `org.admin.role.manage`, and the friend could then change each role. The persons who control the roles must also control who gets admin rights.

Test: An integration test gives a manual role the permission `org.admin.site.manage`. A person with only `org.admin.office.assign` gets 403 for a membership of it. A person with `org.admin.role.manage` gets 201.
