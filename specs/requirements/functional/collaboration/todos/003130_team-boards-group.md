---
id: "003130"
title: The board picker calls the group of the team boards Teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "frontend/src/app/pages/todos/board-picker/todo-board-picker.component.spec.ts:TodoBoardPickerComponent"
implementation:
  - frontend/src/app/pages/todos/board-picker/todo-board-picker.component.ts
scope:
  - frontend/src/app/pages/todos
---

# The board picker calls the group of the team boards Teams

The board picker of the Boards tab must show the boards of the kind `team` (spec 003067) under the group heading `Teams` (`Teams`). Each of these boards, and the board chip while one of them is open, must show the icon of the tab Teams (`network`). The order of the groups is in (spec 003589).

Reason: A board belongs to a team (spec 003067), and the tab is called Teams.
A group `Team` next to `Teams` reads as the same group.

Test: A frontend test shows the board of a team under the heading `Teams` with the icon `network`, and the personal board under `Persönlich`.
