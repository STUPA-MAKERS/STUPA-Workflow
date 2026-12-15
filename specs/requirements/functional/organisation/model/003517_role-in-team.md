---
id: "003517"
title: A role belongs to exactly one team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A role belongs to exactly one team

Each role must belong to exactly one team. A role must have a key, a name in each language and a set of permissions. The key must be unique in the team of the role (409 `role_key_taken`). A role must not move to a different team.

Reason: The global roles and the Gremium roles had two pages and two code paths. One role concept replaces both.

Test: An integration test makes two roles with the same key in two teams and gets 201 for each. A second role with the same key in one team gets 409.
