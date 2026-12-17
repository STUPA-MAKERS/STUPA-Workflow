---
id: "003587"
title: The to-do permissions of a team give the rights on its board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "001062"
  - "001064"
  - "001077"
  - "001078"
  - "000318"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
---

# The to-do permissions of a team give the rights on its board

The rights on the board of a team must come only from the permissions of the person in the team (spec 003706):

| Permission | The holder can |
| --- | --- |
| `team.board.view` | Read the board: its cards, comments, files and history. |
| `team.board.edit` | Make, change, move, archive and transfer the cards. |
| `team.board.configure` | Change the columns, the labels and the settings of the board. |

A read without `team.board.view` must answer 404. A write of a card without `team.board.edit` must answer 403 `todo_write_required`, except for the own card of an assignee (spec 003294) and a comment (spec 003293). A change of the board without `team.board.configure` must answer 403 `todo_configure_required`. The board settings must have no section `Mitglieder`: the tab "Mitglieder" of the team shows who is in the team (spec 003572). A personal board must be only for its owner, and no permission must reach it.

Reason: The three roles `Lesen`, `Bearbeiten` and `Verwalten` of a board said the same as three permissions. With the permissions, a team makes its own roles for its board, and the board needs no member list of its own.

Test: A backend test reads the board with a role that holds only `team.board.view` and gets 403 `todo_write_required` for a new card. A role with `team.board.edit` makes a card and gets 403 `todo_configure_required` for a new column. A role with `team.board.configure` adds the column. A person without a role of the team gets 404.
