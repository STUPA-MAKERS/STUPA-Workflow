---
id: "001060"
title: A free board belongs to no single team
kind: functional
status: replaced
replaced_by:
  - "003585"
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/todos/test_todos_free_boards.py:test_only_the_permission_creates_a_free_board"
implementation:
  - backend/app/modules/todos/models.py
  - backend/app/modules/todos/service/boards.py
  - backend/migrations/versions/c6010961aa02_todo_free_boards.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# A free board belongs to no single team

There must be free boards beside the boards of a team, the personal boards and the boards of a permission. A free board must have a name and a list of members. A member entry must be either a team or one person (spec 003068), and a free board can have any number of both. A free board can have no team at all.

Reason: Work that spans several teams, or a project group of single persons, has no board of its own.

Test: A backend test creates a free board with two teams and one person and reads it as a member of each team and as the person.
