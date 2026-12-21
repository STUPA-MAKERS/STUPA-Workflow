---
id: "003903"
title: A role is changed only on its own page
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-21
structures:
  - "003513"
tests:
  - "frontend/src/app/pages/admin/roles/role-page.component.spec.ts:RolePageComponent"
  - "frontend/src/app/pages/admin/roles/role-page.form.spec.ts:role page form"
implementation:
  - frontend/src/app/pages/admin/roles/role-page.component.ts
  - frontend/src/app/pages/admin/roles/role-page.form.ts
scope:
  - frontend/src/app/pages/admin/roles
  - frontend/src/app/app.routes.ts
---

# A role is changed only on its own page

Each role must have a page of its own at `/admin/roles/<id>`. The page must be a subpage of the admin area "Rollen" and must be built like the other subpages of the admin area. It must be the same page for a role of the root team and for a role of a different team. The page must show the name, the source, the holder limit, the default end of the term and the permissions of the role. It must be the only place where a person changes them: the area must have no dialog and no opened list entry for the change of a role. A new role must start on the same page at `/admin/roles/new?team=<id>`. A person with `org.admin.role.manage` must be able to change the source on the page while the role has no valid holder and no OIDC mapping (spec 003553); else the page must say why the source stays. The holder limit and the default end of the term can be changed only for a role with the source `manual`. While the page holds changes that are not saved, it must ask the person to discard them before the person leaves it. The page must not show the holders of the role (spec 003549).

Reason: One page for each role gives room for its settings and its permissions, and one way to change a role is easier to learn than a dialog for one kind of role and an opened entry for the other.

Test: A UI test presses the button of a role of the root team and of a role of a different team and finds the same page with the name, the source, the holder limit, the default end of the term and the permissions. It sets the holder limit and the default end of the term and saves them. A UI test changes the source of a role without holders and finds the message for a role with a holder. A UI test ticks a permission, goes back, finds the question, and finds the tick still there after "Abbrechen". A UI test opens `/admin/roles/new?team=<id>`, saves a role and finds it in the list of this team.
