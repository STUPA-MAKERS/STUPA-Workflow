---
id: "003573"
title: An old address of a role page opens the new place
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/app.routes.ts
  - frontend/src/app/pages/admin/roles
---

# An old address of a role page opens the new place

The frontend must redirect each old address of the table to its new address and keep the id:

| Old | New |
| --- | --- |
| `/admin/group-mappings` | `/admin/roles?tab=mappings` |
| `/admin/committees/<id>/roles` | `/admin/roles?team=<id>` |
| `/admin/committees/<id>/members` | `/teams/<id>?tab=members` |
| `/admin/committees/<id>/substitutes` | `/teams/<id>?tab=members` |
| `/admin/delegations` | `/admin/roles` |

Reason: Bookmarks and links in mails and in the wiki hold the old addresses.

Test: A frontend unit test opens each old address and lands on the new address with the same id.
