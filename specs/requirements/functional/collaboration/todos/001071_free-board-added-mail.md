---
id: "001071"
title: A person added to a board by hand gets a mail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/todos/test_todos_free_boards.py:test_only_the_permission_creates_a_free_board"
implementation:
  - backend/app/modules/todos/mails.py
  - backend/app/modules/notifications/texts/todos.py
scope:
  - backend/app/modules/todos
  - backend/app/modules/notifications
---

# A person added to a board by hand gets a mail

A person who gets a membership by hand of a role that holds `todo.read` in a team with `board` on must get the mail `todo_board_added`. The mail must have the name of the team, the name of the role and a link to the board. The actor must get no mail. A membership from the OIDC sync or from the migration must send no mail. A person who reads the board before the new membership must get no mail. The mail must be an opt-out kind.

Reason: A person must learn of a new board, but a whole Gremium must not get a mail for each board (the rule of (spec 000325) against mail spam).

Test: A backend test adds a membership by hand and finds one mail. A second role for the same person in the same team sends no mail, and a membership from the OIDC sync sends none.
