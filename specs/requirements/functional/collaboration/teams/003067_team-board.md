---
id: "003067"
title: Every team with the feature board has its own board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
implementation: null
scope:
  - backend/app/modules/todos
  - backend/app/modules/teams
  - backend/migrations
---

# Every team with the feature board has its own board

Every team with `board` on must have exactly one own board, and a team must have no second board. A board must be linked to its team: the board row must store the team. The name of the board is the name of the team. The rights on the board come from the to-do permissions of the team (spec 003587). A different team or a person outside the team gets a right on the board only through a share entry (spec 003917).

Reason: The team decides the board access through the permissions of its roles.

Test: A backend test reads the board of a new team as a holder of "Mitglied", changes a column as a holder of "Leitung" and gets 404 as a person outside the team without a share entry.
