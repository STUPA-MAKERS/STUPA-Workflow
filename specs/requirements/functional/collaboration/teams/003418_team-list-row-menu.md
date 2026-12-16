---
id: "003418"
title: Each row of the Teams has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/teams
  - backend/app/modules/team_pages
scope:
  - frontend/src/app/features/teams
  - backend/app/modules/team_pages
---

# Each row of the Teams has the menu of its detail

Each row of a team on the page Teams (`/teams`) must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the ⋮ menu of the detail of the team, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Mitglieder benachrichtigen | The person holds `members.notify` in the team | Opens the dialog of the detail that writes to the members. |
| Board öffnen | `To-Dos` is on and the team has a board that the person reads | Opens the board. |
| In „Sitzungen“ öffnen | `Sitzungen` is on and the team has `meetings` on | Opens `/meetings?team=<id>` (spec 001871). |
| In „Abstimmungen“ öffnen | `Abstimmungen` is on and the team has `meetings` on | Opens `/voting?team=<id>`. |
| Umbenennen | The person manages the team | Opens the rename dialog of the detail. |
| Team löschen | The person can delete the team (spec 003566) | Asks with the delete dialog of the detail, then deletes the team. |

The owner chose Umbenennen for the row, although it changes a field of the team in a dialog. The entries that only a phone shows in the detail (the calendar and the next meeting) stay out of the row menu, because they stand in for the buttons of the header.

So that a row knows the board of a team, each team of the list `GET /api/teams` must have the field `boardId`: the board of the team when the person reads that board, else null. The detail must take the board of the team from this field.

After a rename or a delete from a row, the list must show the new state. An open detail of a deleted team must close.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the three links and Umbenennen for the Teams.

Test: A unit test of the list compares the entries of a row with the menu of the detail, for a team with and without `members.notify`, a board, `meetings` and the right to manage it. A backend test checks `boardId` for a person who reads the board and for one who does not.
