---
id: "003518"
title: A person holds a role through a membership
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A person holds a role through a membership

A person must hold a role only through a membership, except the role `member` of the root team (spec 003540). A membership must have the person, the role, a term (spec 003507) and a source: `oidc`, `manual` or `bootstrap`. A new membership must have the source of its role (spec 003504). Only a membership that the bootstrap of the admins writes must have the source `bootstrap`. A membership must name who wrote it: the account, or `system` for the sync, the bootstrap and the migration.

Reason: Four tables said that a person holds something: role assignments, group mappings, Gremium memberships and team members. One membership with a term and a source replaces them and gives each role a history.

Test: An integration test gives a person a role and reads one membership with the person, the role, the term, the source of the role and the writer. A unit test finds no permission of a role for a person without a membership of it.
