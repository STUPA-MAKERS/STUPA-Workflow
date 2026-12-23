---
id: "003909"
title: Only the persons who manage or assign roles see the permissions and the holders of a root role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/roles
  - frontend/src/app/pages/admin/roles
---

# Only the persons who manage or assign roles see the permissions and the holders of a root role

The platform must give the permissions and the holders of a role of the root team only to a person with `org.admin.role.manage` or `org.admin.office.assign`. A different person must get such a role with its id, key and name and without its permissions. The list of its holders must answer 404 to this person. The roles of each other team keep the rule of spec 003574.

Reason: Each account reads the root team (spec 003540). Without this rule, each account can read who is an admin and which permissions each role has. The name of a role is not secret: a person who edits a flow must be able to choose a role by its name.

Test: An integration test reads the roles of the root team with an account that has no role. The answer holds the names and no permissions, and the holders of the role `admin` answer 404. With `org.admin.office.assign`, the same requests give the permissions and the holders.
