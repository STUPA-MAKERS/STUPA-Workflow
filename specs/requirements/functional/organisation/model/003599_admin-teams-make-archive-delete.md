---
id: "003599"
title: The page Teams of the Verwaltung makes, archives and deletes a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - frontend/src/app/pages/admin
  - backend/app/modules/teams
---

# The page Teams of the Verwaltung makes, archives and deletes a team

The page Teams of the Verwaltung (spec 003597) must have the button "Team anlegen". It must open the own page of a new team at `/admin/teams/new` with the settings of spec 003598 (spec 003565, 003533); the first save makes the team and opens `/admin/teams/<team id>`. The ⋮ menu of a row must have these entries:

| Entry | Shown for | What it does |
| --- | --- | --- |
| Archivieren | A team that is not archived and is not the root team | Asks for a confirmation, then archives the team (spec 003567). |
| Archivierung aufheben | An archived team | Undoes the archive (spec 003567). |
| Team löschen | Each team that is not the root team | Asks for a confirmation, then deletes the team (spec 003566). |

When the API refuses the archive or the delete with 409 (spec 003566, 003570, 003529), the page must show the cause of the answer and must keep the team. After each of these actions, the list must show the new state.

Reason: The rules of the archive and of the delete are on the server. The page offers the action and shows why the server refuses it, so that the two do not go apart.

Test: A frontend unit test makes a team with the button, lands on its own page and finds its row in the list. It archives a team after the confirmation and finds the team only with the filter "Archiviert", and undoes the archive. A delete that gets 409 `team_has_content` shows the cause and keeps the row. The row of the root team has neither "Archivieren" nor "Team löschen".
