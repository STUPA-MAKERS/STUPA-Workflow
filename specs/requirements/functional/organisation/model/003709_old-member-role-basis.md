---
id: "003709"
title: The migration gives the permissions of the old global role member to the role member
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
structures:
  - "003513"
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/teams
---

# The migration gives the permissions of the old global role member to the role member

The migration must make the role `member` of the root team (spec 003540) from the old global role `member`. The role must keep its id (spec 003525). It must hold the permissions of the old role, changed as spec 003562 says, without a permission of the scope `team`. The migration must make no membership from a `role_assignment` of the old role and no OIDC mapping from a `group_mapping` to it, because each active account holds the role without a membership (spec 003540). The migration must make no role `basis`.

Reason: Each account got the old role `member` at its first login, so the role held the rights of each account. The role `member` of the root team is the role of each active account, so each old and each new account has the same rights as before the migration. The owner decided this on 2026-12-19.

Test: A migration test gives the old role `member` the key `application.read`, one `role_assignment` and one `group_mapping`. After the migration, the role `member` of the root team has the old id and the new key for `application.read`. It has no membership and no OIDC mapping. No role has the key `basis`. An account that logs in for the first time after the migration holds the permission.
