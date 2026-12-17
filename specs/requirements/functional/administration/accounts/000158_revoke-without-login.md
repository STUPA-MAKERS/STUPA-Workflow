---
id: "000158"
title: Memberships from the IdP can be ended without a login
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/admin/principal_revoke.py
  - backend/app/modules/admin/router/principals_router.py
  - frontend/src/app/pages/admin/users/user-revoke
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
---

# Memberships from the IdP can be ended without a login

A person can leave an SSO group and not log in again. A holder of `org.admin.user.revoke_groups` must then be able to clear the stored OIDC groups of that person. The OIDC sync must then end each membership with the source `oidc` of the person (spec 003555, 003556). The action must not change a membership with the source `manual` or `bootstrap`.

Reason: The platform learns of a lost group only at a login. Without this action, a person who never logs in again keeps the roles from the IdP.

Test: An integration test clears the groups of an account with two memberships with the source `oidc` and one with the source `manual`. It finds the first two ended and the third one valid.
