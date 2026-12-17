---
id: "003293"
title: Every member of a board writes comments
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/todos/test_team_boards.py:test_a_reader_is_assigned_comments_and_works_on_the_own_card"
implementation:
  - backend/app/modules/todos/service/comments.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
---

# Every member of a board writes comments

Each member of a board (spec 003292), also one without `team.board.edit`, must be able to write a comment on a card of the board. The comment can have mentions and files. The author must be able to edit and delete the own comments. A person who holds `team.board.view` only through a role of the root team (spec 003575) must not write a comment. A comment on the board of an archived team must answer 409 `team_archived` (spec 003568). The other changes of a card must still need `team.board.edit` and answer 403 `todo_write_required` (spec 003587).

Reason: A reader of a board must be able to ask or answer on a card. This matters most on a card that names the reader as assignee (spec 003292).

Test: A backend test writes, edits and deletes a comment with a role that holds only `team.board.view`. It gets 403 `todo_write_required` for a new title with the same role.
