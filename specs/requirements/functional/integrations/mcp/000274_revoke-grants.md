---
id: "000274"
title: Tokens can be revoked
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/auth/oauth_service.py
  - backend/app/modules/auth/oauth_router.py
  - backend/app/modules/auth/oauth_admin_router.py
  - frontend/src/app/pages/account/grants.component.ts
scope:
  - backend/app/modules/auth
  - backend/app/deps.py
---

# Tokens can be revoked

A user must be able to list and revoke their own grants. A holder of `org.admin.user.manage` must be able to revoke the grant of any person. Both must use the same revocation path.
