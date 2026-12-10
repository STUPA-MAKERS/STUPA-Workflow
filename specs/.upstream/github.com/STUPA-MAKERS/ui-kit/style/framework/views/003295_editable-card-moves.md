---
id: "003295"
title: A card that the board marks as editable moves on a read-only board
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
implementation:
  - views/board/src/todo-board-view.component.ts
  - views/board/src/todo-board-rows-view.component.ts
  - views/board/src/todo-list-view.component.ts
scope:
  - views/board
---

# A card that the board marks as editable moves on a read-only board

A card tile can carry `canEdit`. On a board without `canWrite`, the board view, the rows view and the list view must let the person move each card with `canEdit`. The person can drag it by pointer and by keyboard, ask for the move sheet with a long press on the phone, and use the done circle of the list. Such a drag must stay in its board. The other cards of the board must stay fixed. The quick add and the menu entry of a new card must stay hidden. The read-only tag of a row must stay. A board with `canWrite` must keep its behaviour.

Reason: An app can let a person change only some cards of a board, for example the cards that name the person as assignee.

Test: The unit tests of the board view and the rows view drag a card with `canEdit` on a read-only board. They find no drag on a card without it.
