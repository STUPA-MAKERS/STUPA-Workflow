---
id: "003548"
title: A person with admin.offices does not assign a role to the own account
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
---

# A person with admin.offices does not assign a role to the own account

A person who writes a membership through `admin.offices` must get 403 for an add or a change of a membership of the own account. The rule does not apply to a person who also has `admin.roles`. The removal of an own membership is allowed.

Reason: A person with only `admin.offices` must not give themself the permissions of a role.

Test: An integration test with only `admin.offices` adds a membership for the own account and gets 403. With `admin.roles` too, it gets 201. The removal of the own membership gets 200.
