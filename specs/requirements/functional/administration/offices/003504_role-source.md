---
id: "003504"
title: A role has the source oidc or manual
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/roles
---

# A role has the source oidc or manual

Each role of each team (spec 003517) must have a source: `oidc` or `manual`. A migration must give each role that exists the source `oidc`. The roles that the migration makes from the members of a free team and from a substitute pool (spec 003525) must get the source `manual`. The roles `admin` and `member` of the root team must keep the source `oidc` and their bootstrap. A person with `admin.roles` sets the source when the role is made and can change it on the page of the role. A group mapping to a role with the source `manual` must get 422. A change of the source to `manual` must get 409 while a group mapping to the role exists. A change of the source to `oidc` must get 409 while the role has an assignment that is valid today or later. A change of the source must go into the audit log like the other changes of a role.

Reason: A role with the source `manual` goes from person to person by a decision in the platform, not by a group in the IdP. The source keeps the two ways apart, so a role never gets holders from two places.

Test: An integration test makes a role with the source `manual` and reads it back. A group mapping to it gets 422. A role with a group mapping gets 409 on the change to `manual`.
