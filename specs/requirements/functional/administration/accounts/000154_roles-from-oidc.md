---
id: "000154"
title: Memberships and roles come from OIDC groups, a manual role from an assignment
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
replaces:
  - "000266"
  - "000387"
implementation:
  - backend/app/modules/admin/oidc_mappings.py
  - backend/app/modules/gremien/membership_sync.py
  - frontend/src/app/pages/admin/group-mappings/group-mappings.component.ts
  - backend/app/modules/auth/rbac.py
  - backend/app/modules/auth/bootstrap.py
  - mcp/antragsplattform_mcp/tools
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/deps.py
  - mcp/
---

# Memberships and roles come from OIDC groups, a manual role from an assignment

Gremium memberships and Gremium roles must come only from OIDC groups. On `/admin/group-mappings`, a group links in three separate ways: to a global role, to a Gremium membership or to a Gremium role. One mapping must not combine them. Every principal must hold the role `member`. A global role with the source `oidc` (spec 003504) must come only from a group mapping and from the bootstrap. A global role with the source `manual` must come only from an assignment on the page of the role (spec 003506). The platform must not have another write path for a membership or a role, and no MCP tool must write a membership, a role or an assignment.
