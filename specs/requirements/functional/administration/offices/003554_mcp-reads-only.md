---
id: "003554"
title: The MCP only reads teams, roles, holders and OIDC mappings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - mcp/
  - backend/app/modules/teams
---

# The MCP only reads teams, roles, holders and OIDC mappings

The MCP must have a tool for each read of the teams, the roles, the holders of a role on a date, the memberships of a role and the OIDC mappings. Each tool must act with the rights of the person of the token. No MCP tool must make, change, archive or delete a team, a role, a membership or an OIDC mapping. No MCP tool must switch a feature of a team.

Reason: An agent can answer who holds a role. A change of who may do what stays with a person on a page of the platform.

Test: The MCP tool test reads the teams, the roles, the holders on a date and the OIDC mappings. A test of the tool list finds no tool that calls a write route of `/api/teams`, `/api/roles` or the OIDC mappings.
