---
id: "001072"
title: The board of a team stays its own kind
kind: functional
status: replaced
replaced_by:
  - "003585"
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# The board of a team stays its own kind

Each team must keep exactly one board of the kind `team` (spec 003067), with the rights of (spec 001078). A free board must be the kind `free` with its own member entries. A board of a team must not turn into a free board, and a free board must not turn into a board of a team.

Reason: The board of a team is created and deleted with the team, and its own team is a fixed member. A free board has no such owner.

Test: A backend test creates a team and finds its board of the kind `team`.
