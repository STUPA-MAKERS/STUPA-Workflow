---
id: "000147"
title: Boards per team, per person, per permission and free boards
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/todos/boards.py
  - backend/app/modules/todos/access.py
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
---

# Boards per team, per person, per permission and free boards

There must be one board per team (spec 003067), one personal board per person, free boards (spec 001060) and boards of a permission (spec 003073).
