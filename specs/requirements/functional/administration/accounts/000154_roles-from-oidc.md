---
id: "000154"
title: A membership comes from an OIDC mapping, the page of the role or the bootstrap
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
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

# A membership comes from an OIDC mapping, the page of the role or the bootstrap

A membership (spec 003518) of a role with the source `oidc` must come only from an OIDC mapping (spec 003521) or from the bootstrap. A membership of a role with the source `manual` must come only from the page of the role (spec 003506). Every principal must hold the role `member` of the root team. The platform must not have another write path for a membership, and no MCP tool must write a membership, a role or a mapping.
