---
id: "003586"
title: The action Neues Board makes a team with only the feature board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "001061"
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
---

# The action Neues Board makes a team with only the feature board

The board picker of the Boards tab must have the action `Neues Board` (`New board`) for a person with `team.create` or `admin.teams`, and for no other person. The action must ask for a name and must make a team without a parent with this name and with only `board` on (spec 003565). The new team gets the roles of spec 003545, and the maker gets "Leitung". After the make, the page must open the board of the new team. The permission `todo.create_board` must not exist. The migration must give `team.create` to each role that holds `todo.create_board` (spec 003562).

Reason: A free board is a team (spec 003585), so the right to make a board is the right to make a team. The action stays where a person looks for a new board.

Test: A frontend test shows the action only with `team.create` and sends a team with the feature list `board`. A backend test makes the team and reads its board as the maker, and gets 403 without the permission.
