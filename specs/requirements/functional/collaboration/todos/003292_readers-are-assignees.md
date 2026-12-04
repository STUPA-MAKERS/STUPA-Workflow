---
id: "003292"
title: Every person with a role on a board can be assigned
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-04
replaces:
  - "001065"
implementation:
  - backend/app/modules/todos/access.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# Every person with a role on a board can be assigned

The members of a team board or a free board are the persons with a role on the board: `Lesen`, `Bearbeiten` or `Verwalten` (spec 001062, 001077). The role can come from the team of the board or from an entry of a person or a Gremium. Each member must be able to be assigned and mentioned (spec 000320). The mails of (spec 000325) must follow the same members. An assignment must not change the role: an assigned person with `Lesen` keeps the rights of `Lesen`.

Reason: A card often goes to a person who reads the board and does the work outside of it.

Test: A backend test assigns and mentions a person with `Lesen` and gets no 422 `assignee_not_allowed`.
