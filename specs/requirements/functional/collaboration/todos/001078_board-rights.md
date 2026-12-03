---
id: "001078"
title: Board rights depend on the board kind and its entries
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
replaces:
  - "000318"
tests:
  - "backend/tests/integration/modules/todos/test_todos_free_boards.py:test_a_gremium_board_takes_entries_and_every_member_edits"
implementation:
  - backend/app/modules/todos/access.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# Board rights depend on the board kind and its entries

On the board of a team, each member of the team must read and edit the cards, and each manager of the team must manage the board (the role `Verwalten`) (spec 003067). The other entries of the board (spec 001077) must add their roles. A free board must follow its entries (spec 001062). A personal board must be only for its owner, without an admin bypass. A board of a permission must be for the holders of its permission (spec 003073).

Reason: Every member of a team works on the tasks of the team, and the managers of a team maintain its board.

Test: A backend test edits a card as a member of the team and changes the columns as a manager of the team.
