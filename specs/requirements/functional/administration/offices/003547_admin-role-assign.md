---
id: "003547"
title: Only org.admin.role.manage assigns a role with a sensitive permission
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

# Only org.admin.role.manage assigns a role with a sensitive permission

A role with the source `manual` must be assigned only by a person with `org.admin.role.manage` when the role holds at least one of these permissions:

- a permission whose key starts with `org.admin.`
- `org.backup.manage`
- `org.audit.revert`
- a permission whose key starts with `org.privacy.`

An add, a change or a removal of a membership of such a role by a different person must get 403, also with `org.admin.office.assign`.

Reason: A person with `org.admin.office.assign` could give a friend a role with `org.admin.role.manage`, and the friend could then change each role. A backup holds all data of the platform, and the privacy export holds all data of a person. The persons who control the roles must also control who gets these permissions.

Test: An integration test gives one manual role the permission `org.admin.site.manage`, one `org.backup.manage`, one `org.audit.revert` and one `org.privacy.export`. A person with only `org.admin.office.assign` gets 403 for a membership of each. A person with `org.admin.role.manage` gets 201 for each.
