---
id: "003712"
title: The downgrade of the team migration keeps the data of a used root team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
structures:
  - "003513"
implementation: null
scope:
  - backend/migrations
---

# The downgrade of the team migration keeps the data of a used root team

The downgrade of the migration to the new model (spec 003525) must run without an error when the root team has child teams, a board or other rows. A child team of the root team must become a team without a parent. When a board, an Event or a different row of the old schema refers to the root team, the root team must stay as a team of the old model without a member, and these rows must stay. When no such row refers to it, the downgrade must delete the root team. The downgrade must delete no board, no card and no Event of the root team.

Reason: A person can put a team below the root team and can use the board of the root team. A delete of the root team then breaks a foreign key and stops the downgrade, or it deletes the board with its cards. The downgrade is the way back after a release that fails, so it must work on a used database and lose no data.

Test: A migration test makes a child team of the root team and a card on the board of the root team and runs the downgrade. The child team has no parent, and the board and the card are there. On a database with a root team that no row uses, the downgrade leaves no such team.
