---
id: "000157"
title: An admin merges two accounts
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/admin/principal_merge.py
  - backend/app/modules/admin/router/principals_router.py
  - frontend/src/app/pages/admin/users/user-merge
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
---

# An admin merges two accounts

A holder of `org.admin.user.merge` must be able to merge an old principal into a new one in Verwaltung → Benutzer. A preview must show what changes before the merge runs.
