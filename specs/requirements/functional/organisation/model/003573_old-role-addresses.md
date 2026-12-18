---
id: "003573"
title: An old address of a role page or of the admin page of the teams opens the new place
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/app.routes.ts
  - frontend/src/app/core/routing
  - frontend/src/app/pages/admin/roles
---

# An old address of a role page or of the admin page of the teams opens the new place

The frontend must redirect each old address of the table to its new address and keep the id:

| Old | New |
| --- | --- |
| `/admin/group-mappings` | `/admin/roles?tab=mappings` |
| `/admin/committees` | `/admin/teams` |
| `/admin/committees?open=<id>` | `/admin/teams?open=<id>` |
| `/admin/committees/<id>/roles` | `/admin/roles?team=<id>` |
| `/admin/committees/<id>/members` | `/teams/<id>?tab=members` |
| `/admin/committees/<id>/substitutes` | `/teams/<id>?tab=members` |
| `/admin/teams/<id>/roles` | `/admin/roles?team=<id>` |

Each row with `committees` must be in the table of the old page addresses (spec 000592), and in no other file of the frontend.

Reason: Bookmarks and links in mails and in the wiki hold the old addresses.

Test: A frontend unit test opens each old address and lands on the new address with the same id.
