---
id: "003568"
title: An archived team is read-only and out of the lists
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# An archived team is read-only and out of the lists

An archived team must stay readable to each person who held `team.view` in it on the day before the archive, to each person who holds `team.view` in a role of the root team and to each person with `org.admin.team.manage`. Each write to an archived team and to its data must get 409 `team_archived`, except the undo of the archive. The list of teams and each picker of teams must leave out an archived team. The list of teams must have the filter "Archiviert" (EN "Archived") that shows the archived teams that the person may read.

Reason: The protocols and the board of a team that ended are still a record for the persons who worked in it. The daily lists stay short.

Test: An integration test archives a team. A member of the day before reads its board and gets 409 on a new card. The list of teams does not hold the team, and with the filter "Archiviert" it holds it. A person who held no `team.view` in the team gets 404.
