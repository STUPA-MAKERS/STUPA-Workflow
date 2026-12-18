---
id: "003709"
title: The migration makes the role basis from the old global role member
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
structures:
  - "003513"
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/teams
---

# The migration makes the role basis from the old global role member

The migration must make an ordinary role of the root team from the old global role `member`. The role must keep its id (spec 003525). It must get the key `basis` and the names "Basisrechte" (DE) and "Basic rights" (EN). It must hold the permissions of the old role, changed as spec 003562 says. Each `role_assignment` of the old role must become a membership of the role `basis`, and each `group_mapping` to the old role an OIDC mapping to it (spec 003560). A person with `org.admin.role.manage` must be able to change and delete the role `basis` like each other role. The migration must make the role `member` of spec 003540 as a new role with no permission.

Reason: A person held the old role `member` only through a `role_assignment` or a `group_mapping`, and an admin could give the role permissions. As an ordinary role, it keeps these rights for each person who had them. The role `member` of each account (spec 003540) starts with no right, so an admin decides with intent what each account can do.

Test: A migration test gives the old role `member` the key `application.read`, one `role_assignment` and one `group_mapping`. After the migration, the role with the old id has the key `basis`, the new key for `application.read`, one membership with the source `bootstrap` and one OIDC mapping. The role `member` of the root team holds no permission.
