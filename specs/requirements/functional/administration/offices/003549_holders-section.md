---
id: "003549"
title: The page of a role has a section of its holders
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
  - frontend/src/app/pages/admin/roles
---

# The page of a role has a section of its holders

The page of a role in the admin area "Rollen" (spec 003528) must have a section of the holders. The section must list the memberships of the role with the person and the term, the current ones first and then the history. A person who can assign the role (spec 003506, 003547) must be able to add a membership through a searchable picker of the active accounts (name and e-mail), to change its term and to remove it. Each other person must see the section read-only. A person with `org.admin.office.assign` and without `org.admin.role.manage` must see only the roles with the source `manual`, and on their pages only this section. For a role with the source `oidc`, the section must be read-only for each person.

Reason: One place shows who holds a role and who held it. A person who only gives offices needs no view of the permissions.

Test: A UI test opens the page with only `org.admin.office.assign` and finds only the roles with the source `manual` and only the section of the holders. A UI test with `org.admin.role.manage` finds no add action on a role with the source `oidc`.
