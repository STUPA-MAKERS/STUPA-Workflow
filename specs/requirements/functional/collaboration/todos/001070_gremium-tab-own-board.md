---
id: "001070"
title: The To-Dos tab of a team shows only the board of the team
kind: functional
status: replaced
replaced_by:
  - "003585"
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/todos/service/boards.py
scope:
  - frontend/src/app/features/todos
  - frontend/src/app/features/gremien
---

# The To-Dos tab of a team shows only the board of the team

The tab `To-Dos` of a team and its menu item `Board öffnen` must show only the board of that team (spec 003067), not the free boards that have the team as a member entry.

Reason: The tab shows the work of the team itself. A free board is found in the Boards tab (spec 001067).

Test: A frontend test shows the tab of a team that is also on a free board and finds only the cards of the board of the team.
