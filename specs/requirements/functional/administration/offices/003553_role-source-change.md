---
id: "003553"
title: A change of the source of a role needs a role without valid holders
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

# A change of the source of a role needs a role without valid holders

Only a person with `org.admin.role.manage` must be able to change the source of a role. A change of the source must get 409 `role_source_in_use` while the role has a membership that is valid today or later. A change to `manual` must also get 409 while an OIDC mapping to the role exists. A change to `oidc` must clear the holder limit (spec 003505) and the default end of the term (spec 003512) of the role. The change must go into the audit log like the other changes of a role.

Reason: A membership has the source of its role (spec 003518). A change with valid memberships gives the role holders from two places.

Test: An integration test gets 409 on the change to `manual` for a role with an OIDC mapping and for a role with a valid membership with the source `oidc`. It gets 409 on the change to `oidc` for a role with a valid membership. After a change to `oidc`, the role has no holder limit.
