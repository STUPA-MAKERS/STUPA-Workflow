---
id: "003585"
title: A free board is a team with only the feature board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "001060"
  - "001068"
  - "001069"
  - "001070"
  - "001072"
  - "001075"
  - "001076"
  - "003068"
  - "001063"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
---

# A free board is a team with only the feature board

The platform must have no board of the kind `free`. Each shared board must be the board of a team (spec 003067). A group of persons that needs only a board must be a team with only the feature `board` on. A board must have no parts of its own that a team has:

| Part | Where it is |
| --- | --- |
| The name of the board | The name of the team. |
| The members of the board and their roles | The roles of the team and their memberships (spec 003587). |
| The archive and the delete of the board | The archive and the delete of the team (spec 003566, 003567). |
| The API to make and manage a board | The API of the teams (spec 003074). The routes `POST /api/todos/boards`, `DELETE /api/todos/boards/{id}`, `/archive`, `/restore` and `/entries` must not exist. |

A board must have no member entries: a team or a person that is not in the team gets no right on its board. The transfer rules of a shared board (spec 000321, 000322) must apply to each board of a team. The action `Auf Tagesordnung setzen` (spec 000553) must show only on the board of a team with `meetings` on and must offer the meetings of this team. The tab `To-Dos` of a team must show the board of this team.

Reason: A free board had its own members, its own three roles, its own archive and its own API. A team has each of these parts. One concept for a group of persons with rights replaces two.

Test: A backend test makes a team with only `board` on and reads its board as a member. `POST /api/todos/boards` answers 404. A unit test of the board model finds no kind `free`. A card of a team without `meetings` has no action `Auf Tagesordnung setzen`.
