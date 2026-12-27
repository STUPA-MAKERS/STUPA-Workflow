---
id: "003549"
title: The row menu of a role opens the page of its holders
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
tests:
  - "frontend/src/app/pages/admin/roles/role-holders.component.spec.ts:RoleHoldersComponent"
  - "frontend/src/app/pages/admin/roles/roles-list.component.spec.ts:RolesListComponent"
structures:
  - "003513"
implementation:
  - frontend/src/app/pages/admin/roles/role-holders.component.ts
  - frontend/src/app/pages/admin/roles/roles-list.component.ts
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
  - frontend/src/app/pages/admin/roles
---

# The row menu of a role opens the page of its holders

The row menu of each role in the tab "Rollen" (spec 003902) must have the action "Inhaber". The action must open the page `/admin/roles/<id>/holders`. The page must be built like the other subpages of the admin area and must have the name of the role in its title. The page must list the memberships of the role with the person and the term: under "Aktuell" the memberships that are valid today or start later, under "Früher" the memberships that ended. A person who can assign the role (spec 003506, 003547) must be able to add a membership through a searchable picker of the active accounts with a start date and an end date, to change the term of a membership and to remove it. The form to add a membership or to change its term must be a small dialog on the page. Each other person must see the page read-only. For a role that holds `team.vote.substitute`, a row under "Aktuell" must also name the persons whom the holder represents, or `alle Mitglieder` (EN `all members`) for an empty list (spec 003563). For a person with `org.admin.office.assign`, the menu of this row must have the action "Vertritt" (EN "Substitutes for"), for a role of each source. It must open a small dialog with the represented persons and a search among the voting members of the team. For a role with the source `oidc`, the page must be read-only for each person except this action, and must say that the holders come from the OIDC mappings. The role `member` of the root team (spec 003562) has no memberships, so its row menu must not have the action. No dialog must list the holders of a role. A person with `org.admin.office.assign` and without `org.admin.role.manage` must see the same list with the team filter, but only the roles with the source `manual`, and a row must then have only the name and the row menu with "Inhaber", without the button to the page of the role.

Reason: One place shows who holds a role and who held it. A page of its own keeps the list of persons apart from the settings of the role and follows the form of the page of a role (spec 003903). A person who only gives offices needs no view of the permissions. The list of the represented persons belongs to one holder, so it stands in the row of this holder.

Test: A UI test opens the row menu of a role with the source `manual`, chooses "Inhaber" and finds the page with the current and the earlier memberships; it adds a membership, changes its end date and removes it. A UI test opens the area with only `org.admin.office.assign` and finds the team filter, only the roles with the source `manual`, no button to the page of a role and the action "Inhaber". A UI test with `org.admin.role.manage` finds no add action on the page of the holders of a role with the source `oidc`. A UI test opens "Vertritt" for a holder of a role with `team.vote.substitute`, adds a voting member and finds the name in the row; it removes the member and finds `alle Mitglieder`. A role without this permission has no action "Vertritt".
