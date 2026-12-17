---
id: "003705"
title: The meeting settings of a team and the meeting defaults have their own routes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/team_pages
  - backend/app/modules/admin
  - mcp
---

# The meeting settings of a team and the meeting defaults have their own routes

The API must have these routes, and each route must check its right on the server:

| Route | What it does | Who may call it |
| --- | --- | --- |
| `GET /api/teams/{id}/meeting-settings` | reads the meeting settings of the team | each person who reads the team (spec 003574) |
| `PATCH /api/teams/{id}/meeting-settings` | changes the meeting settings of the team | `org.admin.team.manage` |
| `GET /api/teams/{id}/public-preview` | counts the protocols that the switch of the public protocols publishes | `org.admin.team.manage` |
| `GET /api/teams/{id}/mail-recipients` | reads the extra recipients of the protocol mail (spec 000358) | `org.admin.team.manage` |
| `PUT /api/teams/{id}/mail-recipients` | replaces the extra recipients of the protocol mail | `org.admin.team.manage` |
| `GET /api/admin/meeting-defaults` | reads the meeting defaults (spec 000906) | `org.admin.team.manage` |
| `PUT /api/admin/meeting-defaults` | replaces the meeting defaults | `org.admin.team.manage` |

A person who does not read the team must get 404 from the read of the meeting settings. A person without `org.admin.team.manage` must get 403 from each other route of the table. Each route below `/api/teams/{id}` must give 404 while the feature `meetings` is off in the team (spec 003515). The `PATCH` and the `PUT` of a team must not change an archived team (spec 003568). The MCP server must have no tool for the `PATCH` of the meeting settings (spec 003554).

Reason: The own page of a team in the Verwaltung changes these settings (spec 003598), and the team page shows them. The settings belong to the team, so their routes are below the team. The meeting defaults belong to no team, so their routes are below `/api/admin`.

Test: An integration test calls each route of the table with its right and gets 200. A member without `org.admin.team.manage` reads the meeting settings and gets 403 from each other route. A stranger gets 404 from the read of the meeting settings. Each team route gives 404 for a team with `meetings` off. A test of the tool list finds no tool for the `PATCH` of the meeting settings.
