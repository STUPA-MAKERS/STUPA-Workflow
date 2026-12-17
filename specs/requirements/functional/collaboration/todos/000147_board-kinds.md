---
id: "000147"
title: Boards per team and per person
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/todos/boards.py
  - backend/app/modules/todos/access.py
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
---

# Boards per team and per person

There must be one board per team with the feature `board` on (spec 003067) and one personal board per person. The platform must have no other kind of board (spec 003585).
