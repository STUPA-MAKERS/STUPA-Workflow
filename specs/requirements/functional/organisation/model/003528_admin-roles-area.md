---
id: "003528"
title: The admin area Rollen holds the roles and the OIDC mappings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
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

The admin area "Rollen" (`/admin/roles`) must have the tabs "Rollen" and "Zuordnungen". The tab "Rollen" must list the roles of all teams with a filter by team. The page of a role must show its team, its permissions, its source, its holder limit, its default end of the term and its holders (spec 003549). The tab "Zuordnungen" must list the OIDC mappings (spec 003704). A person with `org.admin.role.manage` must be able to open both tabs. A person with `org.admin.office.assign` and without `org.admin.role.manage` must be able to open only the tab "Rollen", within the limits of spec 003549. The area must open the tab "Zuordnungen" for the address `/admin/roles?tab=mappings`, and it must set the filter to the team for `/admin/roles?team=<id>`. The platform must have no other admin page for the roles of a Gremium, the members of a Gremium, the substitutes of a Gremium or the group mappings. The pages `/admin/group-mappings` and `/admin/delegations` and their entries in the admin navigation must not exist: the two addresses only redirect (spec 003573).

Reason: One area for all roles replaces four pages and three permissions.

Test: A UI test opens the area with `org.admin.role.manage`, filters the roles by a team, opens a role and opens the tab "Zuordnungen". With only `org.admin.office.assign`, the tab "Zuordnungen" is not there. A UI test opens `/admin/roles?tab=mappings` and finds the tab "Zuordnungen" open, and opens `/admin/roles?team=<id>` and finds only the roles of this team. A unit test finds no route and no navigation entry for `group-mappings` and `delegations`.
