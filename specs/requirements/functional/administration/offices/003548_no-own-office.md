---
id: "003548"
title: A person with org.admin.office.assign does not assign a role to the own account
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

# A person with org.admin.office.assign does not assign a role to the own account

A person who writes a membership through `org.admin.office.assign` must get 403 for an add or a change of a membership of the own account. The rule does not apply to a person who also has `org.admin.role.manage`. The removal of an own membership is allowed.

Reason: A person with only `org.admin.office.assign` must not give themself the permissions of a role.

Test: An integration test with only `org.admin.office.assign` adds a membership for the own account and gets 403. With `org.admin.role.manage` too, it gets 201. The removal of the own membership gets 200.
