---
id: "003293"
title: Every person with a role on a board writes comments
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
tests:
  - "backend/tests/integration/modules/todos/test_todos_free_boards.py:test_a_reader_is_assigned_comments_and_works_on_the_own_card"
implementation:
  - backend/app/modules/todos/service/comments.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
---

# Every person with a role on a board writes comments

Each person with a role on a board, also `Lesen` (spec 001062), must be able to write a comment on a card of the board. The comment can have mentions and files. The author must be able to edit and delete the own comments. A holder of only `todo.read_all` (spec 001066) must not write a comment. A comment on an archived board must answer 409 `board_archived` (spec 001068). The other changes of a card must still need `Bearbeiten` and answer 403 `todo_write_required` (spec 000319).

Reason: A reader of a board must be able to ask or answer on a card. This matters most on a card that names the reader as assignee (spec 003292).

Test: A backend test writes, edits and deletes a comment with `Lesen`. It gets 403 `todo_write_required` for a new title with `Lesen`.
