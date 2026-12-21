---
id: "003549"
title: The row menu of a role opens the dialog of its holders
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-21
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
  - frontend/src/app/pages/admin/roles
---

# The row menu of a role opens the dialog of its holders

The row menu of each role in the tab "Rollen" of the admin area "Rollen" (spec 003528) must have the action "Inhaber". The action must open a dialog of its own with the name of the role in its title. The dialog must list the memberships of the role with the person and the term: first the memberships that are valid today or start later, under the heading "Aktuell", then the memberships that ended, under the heading "Früher". The dialog for the change of a role must not show the holders. A person who can assign the role (spec 003506, 003547) must be able to add a membership in the dialog through a searchable picker of the active accounts (name and e-mail) with a start date and an end date, to change the term of a membership and to remove it. Each other person must see the dialog read-only. A person with `org.admin.office.assign` and without `org.admin.role.manage` must see only the roles with the source `manual`, and of each of them only the name and the action "Inhaber". For a role with the source `oidc`, the dialog must be read-only for each person and must say that the holders come from the OIDC mappings. The role `member` of the root team (spec 003562) has no memberships, so its row menu must not have the action.

Reason: One place shows who holds a role and who held it. A dialog of its own keeps the list of persons apart from the permissions of the role. A person who only gives offices needs no view of the permissions.

Test: A UI test opens the row menu of a role with the source `manual`, chooses "Inhaber" and finds the dialog with the current and the earlier memberships; it adds a membership, changes its end date and removes it. A UI test opens the area with only `org.admin.office.assign` and finds only the roles with the source `manual`, no permissions and the action "Inhaber". A UI test with `org.admin.role.manage` finds no add action in the dialog of a role with the source `oidc`.
