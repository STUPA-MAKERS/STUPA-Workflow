---
id: "003528"
title: The admin area Rollen holds the roles and the mappings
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

# The admin area Rollen holds the roles and the mappings

The admin area "Rollen" must have the tabs "Rollen" and "Zuordnungen". The tab "Rollen" must list the roles of all teams with a filter by team. The page of a role must show its permissions, its source, its holder limit, its default end of the term and its holders (spec 003506). The tab "Zuordnungen" must list the OIDC mappings (spec 003521). The pages `/admin/group-mappings`, the Gremium roles, the members of a Gremium and the substitutes of a Gremium must go; an old address must open the new place.

Reason: One area for all roles replaces four pages.

Test: A UI test opens the area, filters the roles by a team and opens a role. An old address of a Gremium role opens that role.
