---
id: "003430"
title: Each row of the Abstimmungen has the menu of its vote
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/features/voting
  - backend/app/modules/voting
scope:
  - frontend/src/app/features/voting
  - backend/app/modules/voting
---

# Each row of the Abstimmungen has the menu of its vote

Each row of a vote on the page Abstimmungen (`/voting`) must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the ⋮ menu of the vote detail, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Starten | A poll or an Umlaufverfahren without a meeting, a draft, and the vote has `canManage` | Opens the vote, as in the detail. |
| Umfrage beenden | A poll without a meeting, open, and the vote has `canManage` | Closes the vote before its end, as in the detail. |
| Abstimmung löschen | A vote without a meeting that is not open, and the vote has `canManage` | Asks with the delete dialog of the detail, then deletes the vote. |

A row without an entry has no ⋮ menu. The entry "Haushaltsplan öffnen" of the detail stays out of the row menu. It leads to another element, and it needs a read check of the plan for each row.

Each vote in the answer of `GET /api/votes` must have the field `canManage`. Its value must be the value of the read of one vote for the person.

After an entry from a row, the list must show the new state. An open detail of the vote must show it too. A deleted vote leaves the list, and its open detail closes.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the Abstimmungen as a stage of their own.

Test: A unit test of the list compares the entries of a row with the menu of the detail. It covers a draft poll, an open poll, a closed poll and a vote of a meeting, with and without `canManage`. It checks that a row without an entry has no ⋮ menu. "Abstimmung löschen" opens the delete dialog, "Starten" and "Umfrage beenden" call the same request as the detail. A backend test checks `canManage` in the list for a person with and without the right.
