---
id: "003282"
title: The board Plattform becomes the board of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/test_migrations.py:test_drop_tickets"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - backend/migrations
---

# The board Plattform becomes the board of a team

The migration that removes the tickets (spec 003283) must create the team `Plattform` without `meetings` (spec 003514). It must make the board of the kind `permission` the board of this team (spec 003067), with its columns, cards and links. Each person whose roles hold `ticket.manage` before the migration must get a membership of the role "Leitung" of the team (spec 003545). After the migration, the platform must have no board of the kind `permission` and no code for it.

Reason: The permission `ticket.manage` goes away with the tickets. A team keeps the board and its people, and the code holds no fixed board and no fixed permission.

Test: A migration test gives a person `ticket.manage` through a role, runs the upgrade and finds the board as the board of the team `Plattform` with the person as `manager`.
