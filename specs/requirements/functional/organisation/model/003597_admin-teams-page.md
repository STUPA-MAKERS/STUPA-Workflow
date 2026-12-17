---
id: "003597"
title: The Verwaltung has the page Teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - frontend/src/app/pages/admin
  - frontend/src/app/layout
  - backend/app/modules/teams
---

# The Verwaltung has the page Teams

The Verwaltung must have the page "Teams" (EN "Teams") at `/admin/teams`. Only a person with `org.admin.team.manage` must be able to open the page. The entry "Teams" must be the first entry of the group `Teams` of the admin navigation. The page must be a list page of the Verwaltung (spec 002690). It must list each team that is not archived, with a child below its parent, and the filter "Archiviert" must show the archived teams (spec 003568). The row of a team must show its name. The rows must not open in place: a press on a row must open the own page of the team at `/admin/teams/<team id>` (spec 003598). The page must read and write through the routes of `/api/teams` (spec 003074).

Reason: The admins need one place that shows all teams and all of their settings. The page stands where the admin page of the old model stood, so a person finds it at the same place.

Test: A frontend unit test opens `/admin/teams` with `org.admin.team.manage` and finds one row for each team, a child below its parent and an archived team only with the filter. A press on a row opens `/admin/teams/<id>`. It finds the entry "Teams" first in the group `Teams` of the admin navigation. Without `org.admin.team.manage`, the navigation has no entry and the route does not open.
