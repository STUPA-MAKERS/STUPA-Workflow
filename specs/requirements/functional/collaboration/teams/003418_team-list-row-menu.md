---
id: "003418"
title: Each row of the Teams has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/features/gremien
  - backend/app/modules/gremien_overview
scope:
  - frontend/src/app/features/gremien
  - backend/app/modules/gremien_overview
---

# Each row of the Teams has the menu of its detail

Each row of a team on the page Teams (`/teams`) must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the ⋮ menu of the detail of the team, in this order.

The row of a Gremium:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Mitglieder benachrichtigen | The own role in the Gremium has `members.notify` | Opens the dialog of the detail that writes to the members. |
| Board öffnen | `To-Dos` is on and the Gremium has a board that the person reads | Opens the board. |
| In „Sitzungen“ öffnen | `Sitzungen` is on | Opens `/meetings?committee=<id>` (spec 001871). |
| In „Abstimmungen“ öffnen | `Abstimmungen` is on | Opens `/voting?committee=<id>`. |

The row of a team without a Gremium:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Board öffnen | `To-Dos` is on, the team has a board, and the person is a member or a manager of the team | Opens the board. |
| Umbenennen | The person manages the team | Opens the rename dialog of the detail. |
| Team löschen | The person manages the team | Asks with the delete dialog of the detail, then deletes the team. |

The owner chose Umbenennen for the row, although it changes a field of the team in a dialog. The entries that only a phone shows in the detail (the calendar, the next meeting and the page of the Verwaltung) stay out of the row menu, because they stand in for the buttons of the header.

So that a row knows the board of a Gremium, each Gremium of the list `GET /api/committees/overview` must have the field `boardId`: the board of its team when the person reads that board, else null. The detail must take the board of the Gremium from this field.

After a rename or a delete from a row, the list must show the new state. An open detail of a deleted team must close.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the three links and Umbenennen for the Teams.

Test: A unit test of the list compares the entries of a row with the menu of the detail, for a Gremium with and without `members.notify` and a board, and for a free team with and without the right to manage it. A backend test checks `boardId` for a person who reads the board and for one who does not.
