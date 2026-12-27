---
id: "003528"
title: The admin area Rollen has the tabs Rollen and Zuordnungen
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
replaces:
  - "002692"
  - "002590"
tests:
  - "frontend/src/app/pages/admin/roles/roles-area.component.spec.ts:RolesAreaComponent"
structures:
  - "003513"
implementation:
  - frontend/src/app/pages/admin/roles/roles-area.component.ts
scope:
  - frontend/src/app/pages/admin/roles
  - frontend/src/app/app.routes.ts
---

# The admin area Rollen has the tabs Rollen and Zuordnungen

The admin area "Rollen" (`/admin/roles`) must have the tab "Rollen" (spec 003902) and the tab "Zuordnungen" (spec 003904). A person with `org.admin.role.manage` must be able to open both tabs. A person with `org.admin.office.assign` and without `org.admin.role.manage` must be able to open only the tab "Rollen". The same holds for a person with only `team.role.manage` in a team. The address `/admin/roles?tab=mappings` must open the tab "Zuordnungen". The platform must have no other admin page for the roles of a team or for the OIDC mappings. The page `/admin/delegations` must stay: it lists the vote delegations of the meetings and holds no role.

Reason: One area for all roles replaces four pages and three permissions.

Test: A UI test opens the area with `org.admin.role.manage` and finds both tabs. With only `org.admin.office.assign`, and with only `team.role.manage` in a team, it finds no tab "Zuordnungen". A UI test opens `/admin/roles?tab=mappings` and finds the tab "Zuordnungen" open. A unit test finds no route and no navigation entry for `group-mappings` and for `teams/:id/roles`, and finds the route `delegations`.
