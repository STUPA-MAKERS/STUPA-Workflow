---
id: "003077"
title: A team with the feature info has an Info tab
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/team_pages/info.py
  - backend/app/modules/team_pages/router.py
  - frontend/src/app/features/gremien/gremium-detail/gremium-detail.component.ts
  - frontend/src/app/features/gremien/gremium-info-dialog/gremium-info-dialog.component.ts
  - mcp/antragsplattform_mcp/tools/committees.py
scope:
  - backend/app/modules/team_pages
  - frontend/src/app/features/gremien
  - mcp
---

# A team with the feature info has an Info tab

The page of a team with `info` on must have the tab Info. The tab must show one Markdown text and a list of labelled links. Each person who may read the team (spec 003574) must be able to read it. Only a person with the right of spec 001011 must be able to change it. A save must send the version that the editor read, and another version must give 409 `team_info_version_conflict`. A save must write an audit entry. The API must offer `GET` and `PUT /api/teams/{id}/info`, and the MCP server must have a tool for each.

Reason: A team needs one place for its purpose, its contacts and its links.

Test: A backend test reads and saves the Info with `info.write`, gets 403 as a member with only `team.manage` and 409 for an old version. A frontend unit test shows the tab and the edit action only with the right.
