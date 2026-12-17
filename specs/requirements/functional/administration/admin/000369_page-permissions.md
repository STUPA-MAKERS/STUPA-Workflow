---
id: "000369"
title: Each admin page needs a permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/shared/permissions.py
  - backend/app/modules/admin/router/deps.py
scope:
  - backend/app/modules/admin
  - frontend/src/app/pages/admin
---

# Each admin page needs a permission

Each admin page must need a permission of the catalogue (spec 003537). One permission can open several pages (spec 003580, 003581). A read that several pages share must accept any of their permissions.

Reason: The server decides who opens a page of Verwaltung. One permission for pages that the same person uses keeps the role matrix short.

Test: A backend unit test calls a route of each admin page without a permission and gets 403.
