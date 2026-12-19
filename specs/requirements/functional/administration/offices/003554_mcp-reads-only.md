---
id: "003554"
title: The MCP only reads teams, roles and holders
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
structures:
  - "003513"
implementation: null
scope:
  - mcp/
  - backend/app/modules/teams
---

# The MCP only reads teams, roles and holders

The MCP must have a tool for each read of the teams, the roles, the holders of a role on a date and the memberships of a role. The MCP must have no tool for the OIDC mappings, because no OAuth scope holds `org.admin.role.manage` (spec 003590). Each tool must act with the rights of the person of the token. No MCP tool must make, change, archive or delete a team, a role, a membership or an OIDC mapping. No MCP tool must switch a feature of a team. No MCP tool must change the meeting settings of a team (spec 003705).

These three tools write below `/api/teams` and are the only exceptions: `set_team_info` saves the Info of a team (spec 001011), `notify_team_members` sends a message to the members (spec 001851) and `set_team_mail_recipients` replaces the extra recipients of the protocol mail (spec 003705). Each of them must need the right of its route and its OAuth scope (spec 003590).

Reason: An agent can answer who holds a role. A change of who may do what stays with a person on a page of the platform. The three tools of the exceptions change no team, no role and no membership.

Test: The MCP tool test reads the teams, the roles and the holders on a date. A test of the tool list finds no tool that calls a route of the OIDC mappings. A test of the tool list finds no tool that calls a write route of `/api/roles`. It finds the three tools of the exceptions and no other tool that calls a write route of `/api/teams`.
