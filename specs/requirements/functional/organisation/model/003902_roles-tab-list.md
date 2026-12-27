---
id: "003902"
title: The tab Rollen lists the roles of one team, the same way for each team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
tests:
  - "frontend/src/app/pages/admin/roles/roles-list.component.spec.ts:RolesListComponent"
structures:
  - "003513"
implementation:
  - backend/app/modules/roles/router.py
  - frontend/src/app/pages/admin/roles/roles-list.component.ts
scope:
  - backend/app/modules/roles
  - frontend/src/app/pages/admin/roles
  - frontend/src/app/app.routes.ts
---

# The tab Rollen lists the roles of one team, the same way for each team

The tab "Rollen" (spec 003528) must have a filter by team and must list the roles of the chosen team. Without a choice, the filter must be on the root team. The address `/admin/roles?team=<id>` must set the filter to this team. For a person with `org.admin.role.manage` or `org.admin.office.assign`, the filter must list each team that is not archived. For a person with only `team.role.manage`, the filter must list the teams whose roles the person can change (spec 003546), and without a choice it must be on the first of them. The list must be the same for the root team and for each other team: one row for each role with the name of the role, a button that opens the page of the role (spec 003903), and the row menu. A row must not show the permissions of the role, and it must not open in place.

Reason: A role of the organisation and a role of a team are the same thing in the team model, so the area shows them and changes them in one way. A person who changes only the roles of some teams has no use for the other teams.

Test: A UI test opens the tab and finds the roles of the root team. It sets the filter to a team and finds the roles of this team with the same row parts and no permission in a row. A UI test opens `/admin/roles?team=<id>` and finds only the roles of this team. A person with `org.admin.role.manage` and no role of a team finds each team in the filter. A person with only `org.admin.office.assign` finds each team in the filter, also a team without a role with the source `manual`. A person with `team.role.manage` in one team finds only this team. A person with `team.role.manage` from a role of the root team finds each team other than the root team.
