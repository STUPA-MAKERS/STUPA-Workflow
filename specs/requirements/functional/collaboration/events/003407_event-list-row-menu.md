---
id: "003407"
title: Each row of the Veranstaltungen has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/events
scope:
  - frontend/src/app/pages/events
---

# Each row of the Veranstaltungen has the menu of its detail

Each row of an Event on the page Veranstaltungen must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the actions of the detail, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Folgeveranstaltung anlegen | Always | Opens the form of a new Event from this Event, as in the detail. |
| Löschen | Always | Asks with the dialog of the detail, then deletes the Event. |

"Bearbeiten" stays out of the row menu (spec github.com/STUPA-MAKERS/ui-kit:003405). After a delete from a row, the list must read its rows again. An open detail of the Event must close.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole Event on its row. Each person who sees an Event is in its team and can use both actions.

Test: A unit test of the page compares the entries of a row with the actions of the detail. Löschen asks first and then deletes.
