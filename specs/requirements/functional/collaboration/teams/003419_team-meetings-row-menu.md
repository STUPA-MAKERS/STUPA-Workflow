---
id: "003419"
title: Each row of the tab Sitzungen of a team has the menu of its meeting
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - frontend/src/app/features/gremien/gremium-meetings
  - backend/app/modules/gremien_overview
scope:
  - frontend/src/app/features/gremien/gremium-meetings
  - backend/app/modules/gremien_overview
---

# Each row of the tab Sitzungen of a team has the menu of its meeting

Each row of a meeting in the tab Sitzungen of a team with `meetings` on (spec 003527) must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries are the entries of a row on the page Sitzungen (spec 003417), from the same function, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Sitzung bearbeiten | The meeting has `canEdit` | Opens the settings dialog of the meeting page for the meeting. |
| Sitzung löschen | The meeting has `canDelete` | Asks with the delete dialog of the meeting page, then deletes the meeting. |

A row without an entry has no ⋮ menu.

Each meeting in the answer of `GET /api/committees/{id}/meetings` must have the fields `canEdit` and `canDelete`. Their values must be the values of the read of one meeting for the person.

The dialogs need the whole meeting. An entry must read the meeting with `GET /api/meetings/{id}` and then open its dialog in the tab. If the read fails, the tab must open no dialog and show the toast "Aktion fehlgeschlagen." (`meetings.toast.actionFailed`).

After a save or a delete from a row, the tab must load its meetings again. A deleted meeting leaves the tab.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The owner chose the settings and the delete for the rows of meetings. The owner also chose the tab Sitzungen of a team as a stage of its own.

Test: A unit test of the tab compares the entries of a row with the entries of the page Sitzungen, with and without `canEdit` and `canDelete`. It checks that a row without an entry has no ⋮ menu. "Sitzung bearbeiten" reads the meeting and opens the settings dialog, "Sitzung löschen" the delete dialog; a failed read opens no dialog. A backend test checks `canEdit` and `canDelete` in the tab for a person with and without the rights.
