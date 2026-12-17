---
id: "003588"
title: The migration makes a team of each free board and roles of its entries
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - backend/migrations
---

# The migration makes a team of each free board and roles of its entries

The migration must change the free boards and the member entries of all boards as follows:

| Old rows | New rows |
| --- | --- |
| A free board | A team without a parent, with the name of the board and only `board` on. The board becomes the board of this team and keeps its id, columns, labels, cards and links. |
| An archived free board | The same, and the team is archived. |
| The board roles of a free board | Three roles of the new team with the source `manual`: "Lesen" with `team.view` and `team.board.view`; "Bearbeiten" with these and `team.board.edit`; "Verwalten" with these and `team.board.configure` and `team.role.manage`. |
| A person entry of a free board | A membership of the role of the entry for the person. |
| A team entry of a free board | A membership of the role of the entry for each person who is a member of the named team on the day of the migration. |
| A person entry or a team entry on the board of a team (the old spec 001077) | In the team of the board, the roles "Board: Lesen" with `team.board.view`, "Board: Bearbeiten" with `team.board.view` and `team.board.edit`, and "Board: Verwalten" with these and `team.board.configure`. The migration makes a role only when an entry needs it. The memberships follow the two rows above. |

A person whom several entries of one board cover must get one membership, of the highest role. The start date of a membership must be the day of `created_at` of the entry. A person who is a member of the team of the board through a different role must get no membership from an entry that gives no more than the roles of the person. After the migration, the platform must have no table of board entries.

Reason: No person must lose a board with the migration. A team entry followed the members of its team on each read. A role cannot follow a different team, so the migration fixes the persons of the day, and a person with `team.role.manage` keeps the list after that.

Test: A migration test makes a free board with a person entry `Bearbeiten`, a team entry `Lesen` of a team with two members and an archived free board. After the migration it reads three teams with only `board` on, one of them archived, the three roles, one membership of "Bearbeiten" and two of "Lesen". It reads the board with its old id.
