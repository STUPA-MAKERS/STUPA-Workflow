---
id: "003528"
title: The admin area Rollen holds the roles and the OIDC mappings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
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

The admin area "Rollen" (`/admin/roles`) must have the tabs "Rollen" and "Zuordnungen". The tab "Rollen" must have a filter by team and must show the roles of the chosen team with their permissions. Without a choice, the filter must be on the root team. For a person with `org.admin.role.manage`, the filter must list each team that is not archived. While the tab "Rollen" holds changes that are not saved, a change of the filter or of the tab must first ask the person to discard them. The page of a role must show its team, its permissions, its source, its holder limit, its default end of the term and its holders (spec 003549). The tab "Zuordnungen" must show one entry for each OIDC group that has an OIDC mapping (spec 003704). Below the group, the entry must list each role that the group gives, with the team of the role. A person must be able to add a role to a group and to remove a role from a group in the entry. A new entry must take the name of an OIDC group and at least one role. An OIDC mapping must have no condition and no other field. A person with `org.admin.role.manage` must be able to open both tabs. A person with `org.admin.office.assign` and without `org.admin.role.manage` must be able to open only the tab "Rollen", within the limits of spec 003549. The area must open the tab "Zuordnungen" for the address `/admin/roles?tab=mappings`, and it must set the filter to the team for `/admin/roles?team=<id>`. The platform must have no other admin page for the roles of a team or for the group mappings. The pages `/admin/group-mappings` and `/admin/teams/<id>/roles` and the entry of the group mappings in the admin navigation must not exist: the two addresses only redirect (spec 003573). The page `/admin/delegations` must stay. It lists the vote delegations of the meetings and holds no role.

Reason: One area for all roles replaces four pages and three permissions. The overview of the vote delegations is the only place where an admin sees and revokes the delegation of a different person, so it stays a page of its own.

Test: A UI test opens the area with `org.admin.role.manage`, finds the roles of the root team, sets the filter to a team, finds the roles of this team and opens the tab "Zuordnungen". With only `org.admin.office.assign`, the tab "Zuordnungen" is not there. A UI test opens `/admin/roles?tab=mappings` and finds the tab "Zuordnungen" open, and opens `/admin/roles?team=<id>` and finds only the roles of this team. A UI test finds one entry for a group with two mappings and both roles below it, adds a third role to the group and removes one. A UI test ticks a permission, sets the filter to a team, finds the question, and finds the tick still there after "Abbrechen". A person with `org.admin.role.manage` and no role of a team finds each team in the filter. A unit test finds no route and no navigation entry for `group-mappings` and for `teams/:id/roles`, and finds the route `delegations`.
