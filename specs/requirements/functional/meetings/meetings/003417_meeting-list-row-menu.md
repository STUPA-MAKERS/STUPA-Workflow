---
id: "003417"
title: Each row of the Sitzungen has the menu of its meeting page
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/features/meetings
  - backend/app/modules/livevote
scope:
  - frontend/src/app/features/meetings
  - backend/app/modules/livevote
---

# Each row of the Sitzungen has the menu of its meeting page

Each row of a meeting on the page Sitzungen (`/meetings`), in the groups and in the hits of a search, must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the ⋮ menu of the meeting page, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Sitzung bearbeiten | The meeting has `canEdit` | Opens the settings dialog of the meeting page for the meeting. |
| Sitzung löschen | The meeting has `canDelete` | Asks with the delete dialog of the meeting page, then deletes the meeting. |

The owner chose the settings ("Sitzung bearbeiten") for the row, although they change fields of the meeting in a dialog. Every other entry of the meeting page stays out of the row menu, because it opens a panel or a sheet, starts or ends the meeting, or acts on the protocol.

A closed meeting with a final protocol locks every setting (spec 000982). So that the dialog from a row knows this lock, each meeting that the API answers must have the field `protocolFinal`: true when the protocol of the meeting is final.

After a save or a delete from a row, the list must show the new state. A deleted meeting leaves the list.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the settings and the delete for the Sitzungen.

Test: A unit test of the list compares the entries of a row with the menu of the meeting page, with and without `canEdit` and `canDelete`. "Sitzung löschen" opens the delete dialog, "Sitzung bearbeiten" the settings dialog. A backend test checks `protocolFinal` in the list and in the read of one meeting.
