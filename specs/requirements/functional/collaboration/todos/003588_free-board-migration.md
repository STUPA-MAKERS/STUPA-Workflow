---
id: "003588"
title: The migration makes a team of each free board and keeps the share entries
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - backend/migrations
---

# The migration makes a team of each free board and keeps the share entries

The migration must change the free boards and the member entries of all boards as follows:

| Old rows | New rows |
| --- | --- |
| A free board | A team without a parent, with the name of the board and only `board` on. The board becomes the board of this team and keeps its id, columns, labels, cards and links. |
| An archived free board | The same, and the team is archived. |
| A member entry of a free board or of the board of a team | A share entry of the same board with the same team or person and the same level (spec 003917). |

The migration must make no membership and no role from a member entry. The new team of a free board must have only the roles that each new team gets, without a membership.

Reason: No person must lose a board with the migration, and no person must become a member of a team only because of a board. A share entry of a team follows the members of this team, as before.

Test: A migration test makes a free board with a person entry `Verwalten`, a team entry `Lesen` of a team with two members and an archived free board, and a person entry on the board of a team. After the migration it reads one new team for each free board with only `board` on, one of them archived, the old ids of the boards, the same entries with the same levels and no new membership. The downgrade gives the free boards and their entries back.
