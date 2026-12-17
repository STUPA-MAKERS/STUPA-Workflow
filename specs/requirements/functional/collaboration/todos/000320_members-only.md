---
id: "000320"
title: Only members are assigned or mentioned
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/todos/access.py
  - backend/app/modules/todos/service/base.py
  - backend/app/modules/todos/service/comments.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
---

# Only members are assigned or mentioned

An assignee or a mention must be a member of the board (spec 003292). A person who holds `team.board.view` or `team.board.edit` in a team only through a role of the root team is not a member of its board (spec 003575).
