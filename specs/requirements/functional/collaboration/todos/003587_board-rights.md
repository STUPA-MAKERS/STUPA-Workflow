---
id: "003587"
title: The to-do permissions of a team give the rights on its board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "001062"
  - "001064"
  - "001077"
  - "001078"
  - "000318"
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
---

# The to-do permissions of a team give the rights on its board

The rights on the board of a team must come only from the permissions of the person in the team (spec 003522):

| Permission | The holder can |
| --- | --- |
| `todo.read` | Read the board: its cards, comments, files and history. |
| `todo.write` | Make, change, move, archive and transfer the cards. |
| `todo.configure` | Change the columns, the labels and the settings of the board. |

A read without `todo.read` must answer 404. A write of a card without `todo.write` must answer 403 `todo_write_required`, except for the own card of an assignee (spec 003294) and a comment (spec 003293). A change of the board without `todo.configure` must answer 403 `todo_configure_required`. The board settings must have no section `Mitglieder`: the tab "Mitglieder" of the team shows who is in the team (spec 003572). A personal board must be only for its owner, and no permission must reach it.

Reason: The three roles `Lesen`, `Bearbeiten` and `Verwalten` of a board said the same as three permissions. With the permissions, a team makes its own roles for its board, and the board needs no member list of its own.

Test: A backend test reads the board with a role that holds only `todo.read` and gets 403 `todo_write_required` for a new card. A role with `todo.write` makes a card and gets 403 `todo_configure_required` for a new column. A role with `todo.configure` adds the column. A person without a role of the team gets 404.
