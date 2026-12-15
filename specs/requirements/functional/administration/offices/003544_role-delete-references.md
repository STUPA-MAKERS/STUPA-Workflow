---
id: "003544"
title: A role that a configuration names is not deleted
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
  - backend/app/modules/flow
  - backend/app/modules/protocol
---

# A role that a configuration names is not deleted

The delete of a role must get 409 `role_in_use` while one of these names the role:

- A signature field of a document form (spec 003341).
- A guard `roleIs` or `applicantRoleIs` of the active flow or of a draft of the flow (spec 003523).
- The Vorsitz role of a team (spec 003381).
- A signature field of the assignment of the protocol (spec 003350).

The answer must list each reference with its kind and its name.

Reason: A reference to a deleted role fails without a sign: a guard is never true and a signature field stays empty. The list tells the admin what to change first.

Test: An integration test names a role in each of the four places and gets 409 with the reference on each delete. After the removal of the references, the delete gets 204.
