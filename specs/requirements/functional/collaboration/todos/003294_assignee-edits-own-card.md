---
id: "003294"
title: An assigned reader works on the own card
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/todos/test_team_boards.py:test_a_reader_is_assigned_comments_and_works_on_the_own_card"
implementation:
  - backend/app/modules/todos/service/base.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# An assigned reader works on the own card

A member of a board without `team.board.edit` can be an assignee of a card (spec 003292). That person must be able to work on that card like a person with `team.board.edit`. The person can change the title, the description, the due date, the labels, the checklist, the links and the files. The person can move the card to another column of the board, also into the done column. The person must not change the assignees of the card. The person must not archive or restore the card. The person must not transfer the card to another board, put it on an agenda or create a card. Such a change must answer 403 `todo_write_required`. The right ends when the person is no longer an assignee. The board must mark such a card as writable for the person.

Reason: The person who does the work on a card must keep it current. The person needs no right on the other cards of the board for that.

Test: A backend test changes the title of the own card and moves it as an assigned reader. It gets 403 `todo_write_required` for a card of the same board without the assignment and for a new assignee.
