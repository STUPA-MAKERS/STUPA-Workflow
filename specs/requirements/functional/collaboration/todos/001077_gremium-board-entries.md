---
id: "001077"
title: A board of a team takes more teams and persons
kind: functional
status: replaced
replaced_by:
  - "003587"
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/todos/test_todos_free_boards.py:test_a_gremium_board_takes_entries_and_every_member_edits"
  - "frontend/src/app/pages/todos/board-settings/todo-board-settings.component.spec.ts:TodoBoardSettingsComponent"
implementation:
  - backend/app/modules/todos/service/boards.py
  - frontend/src/app/pages/todos/board-settings/todo-board-settings.component.ts
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# A board of a team takes more teams and persons

A board of a team must take more member entries like a free board (spec 001060, 001062): any number of other teams and persons (spec 003068), each with the role `Lesen`, `Bearbeiten` or `Verwalten`.

Its own team must be a fixed entry that cannot be removed or changed. The managers of the board (spec 001078) and the admins must be able to add, change and remove the other entries in the section `Mitglieder` of the board settings, with the picker of (spec 003071).

Reason: The work of a team often needs a person or another team that is not a member of it.

Test: A backend test adds a person with `Bearbeiten` to the board of a team, writes a card as that person, and removes the own team entry with 409 `own_team_entry`.
