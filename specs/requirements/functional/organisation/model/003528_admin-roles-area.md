---
id: "003528"
title: The admin area Rollen holds the roles and the OIDC mappings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "002692"
  - "002590"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The admin area Rollen holds the roles and the OIDC mappings

The admin area "Rollen" (`/admin/roles`) must have the tabs "Rollen" and "Zuordnungen". The tab "Rollen" must list the roles of all teams with a filter by team. The page of a role must show its team, its permissions, its source, its holder limit, its default end of the term and its holders (spec 003549). The tab "Zuordnungen" must list the OIDC mappings (spec 003704). A person with `org.admin.role.manage` must be able to open both tabs. A person with `org.admin.office.assign` and without `org.admin.role.manage` must be able to open only the tab "Rollen", within the limits of spec 003549. The platform must have no other admin page for the roles of a Gremium, the members of a Gremium, the substitutes of a Gremium or the group mappings.

Reason: One area for all roles replaces four pages and three permissions.

Test: A UI test opens the area with `org.admin.role.manage`, filters the roles by a team, opens a role and opens the tab "Zuordnungen". With only `org.admin.office.assign`, the tab "Zuordnungen" is not there.
