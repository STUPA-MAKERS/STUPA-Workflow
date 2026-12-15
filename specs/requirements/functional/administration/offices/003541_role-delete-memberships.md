---
id: "003541"
title: A role with a membership is not deleted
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

# A role with a membership is not deleted

The delete of a role that has a membership, also an ended one, must get 409 `role_has_memberships`.

Reason: The history of a role must stay complete. A deleted role takes the answer to the question who held it.

Test: An integration test ends the only membership of a role and gets 409 on the delete of the role. A role that never had a membership is deleted with 204.
