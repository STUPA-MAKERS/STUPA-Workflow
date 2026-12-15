---
id: "003074"
title: Teams have an API and read tools in the MCP
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/gremien
  - mcp
---

# Teams have an API and read tools in the MCP

The API must list, read, make, rename, move, archive and delete teams, switch their features and change their roles and memberships under `/api/teams` and `/api/roles`. Each route must check on the server the rights of spec 003506, 003526, 003546, 003565, 003566, 003567 and 003569. The MCP server must have a tool for each read route and no tool for a write route (spec 003554).

Reason: The pages and other clients use one API. A change of who may do what stays with a person (spec 003554).

Test: A backend test calls each route without the right and gets 403 or 404.
