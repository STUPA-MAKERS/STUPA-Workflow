---
id: "003074"
title: Teams have an API and read tools in the MCP
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/modules/teams
  - mcp
---

# Teams have an API and read tools in the MCP

The API must list, read, make, rename, move, archive and delete teams, switch their features and change their roles and memberships under `/api/teams` and `/api/roles`. Each route must check on the server the rights of spec 003506, 003526, 003546, 003565, 003566, 003567 and 003569. The reads of a team page (the overview, the members, the meetings, the decisions, the attendance, the logo and the meeting settings) must be routes below `/api/teams`. No path of the API must hold the segment `committees` or a segment that starts with `committee-`. A request for such a path must get 404. The MCP server must have a tool for each read route and no tool for a write route (spec 003554). No name of an MCP tool and no parameter of an MCP tool must hold `gremium`, `gremien` or `committee`.

Reason: The pages and other clients use one API. A change of who may do what stays with a person (spec 003554). Two families of routes for one thing give two sets of rights checks.

Test: A backend test calls each route without the right and gets 403 or 404. A backend unit test reads the paths of the OpenAPI document and finds no segment `committees` and none that starts with `committee-`. An MCP unit test reads the names and the parameters of all tools and finds none of the three words.
