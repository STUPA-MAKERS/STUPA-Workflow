---
id: "003589"
title: The board picker has the groups Persönlich and Teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "001067"
implementation: null
scope:
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# The board picker has the groups Persönlich and Teams

The board picker of the Boards tab must show the personal board in the group `Persönlich` and then each board of a team that the person reads (spec 003587) in the group `Teams`, sorted by the name of the team. The picker must have no group `Weitere Boards`. The meta-board `Alle` and `Meine To-Dos` must include each of these boards. The route of a board must be `/todos/<boardId>`. A group heading must not show a count. The board of an archived team must not show in the picker, in `Alle`, in `Meine To-Dos` or in the search.

Reason: A free board is the board of a team (spec 003585), so it stands with the other team boards. A team can switch more features on later, and its board must not change its group then.

Test: A frontend test shows the board of a team with only `board` on in the group `Teams` and finds no group `Weitere Boards`.
