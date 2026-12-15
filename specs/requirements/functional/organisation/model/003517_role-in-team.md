---
id: "003517"
title: A role belongs to one team and has permissions of one catalogue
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

# A role belongs to one team and has permissions of one catalogue

Each role must belong to exactly one team. A role must have a key that is unique in its team, a name in each language and a set of permissions. The platform must have one permission catalogue. Each permission must have the scope `organisation` or `team`. A role of the root team can hold permissions of both scopes; a role of a different team must hold only permissions of the scope `team` (422). A permission of the scope `team` acts only in the team of the role. A role of the root team that holds a permission of the scope `team` gives it in each team. The role `admin` of the root team must hold each permission of the scope `organisation` and only the permissions of the scope `team` that are given to it.

Reason: Today the global roles and the Gremium roles have two catalogues, two pages and two code paths. One role concept with a scope on each permission replaces both.

Test: A unit test checks that each permission of the catalogue has a scope. An integration test gets 422 for a permission of the scope `organisation` on a role of a non-root team. A person with a team permission in team A has it not in team B. A person with only the role `admin` has no `vote.cast` in a team.
