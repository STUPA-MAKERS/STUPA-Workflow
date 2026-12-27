---
id: "003292"
title: Every member of a team who reads its board can be assigned
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
replaces:
  - "001065"
tests:
  - "backend/tests/integration/modules/todos/test_team_boards.py:test_a_reader_is_assigned_comments_and_works_on_the_own_card"
implementation:
  - backend/app/modules/todos/access.py
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# Every member of a team who reads its board can be assigned

The members of the board of a team are the members of the team (spec 003519) who hold `team.board.view` in the team, and the persons whom a share entry of the board covers (spec 003917). Each member of the board must be able to be assigned and mentioned (spec 000320). The mails of (spec 000325) must follow the same members. An assigned person without `team.board.edit` gets the rights of (spec 003294) on the card.

Reason: A card often goes to a person who reads the board and does the work outside of it.

Test: A backend test assigns and mentions a person whose role holds only `team.board.view` and gets no 422 `assignee_not_allowed`. It assigns a person with a share entry of the level `Lesen`. It gets 422 for a person who holds `team.board.view` only through a role of the root team.
