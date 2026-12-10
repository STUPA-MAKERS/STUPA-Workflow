---
id: "003404"
title: Each row of the Dokumente has a menu with Herunterladen and Löschen
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/documents
scope:
  - frontend/src/app/pages/documents
---

# Each row of the Dokumente has a menu with Herunterladen and Löschen

Each row of the list on the page Dokumente must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:001920) with these entries:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Herunterladen | Always | Downloads the PDF of the current version of the document, as the action of its detail (spec 003309). |
| Löschen | The person can delete the document (spec 003359) | Opens the same confirm dialog as the action of its detail. After the delete, the row leaves the list. |

While the multiple selection is on (spec 003284), the rows must show no menu.

Reason: The other lists with a row menu give the actions of a row without its detail. Herunterladen and Löschen are the actions that a person uses for one document most often.

Test: A unit test of the page finds Herunterladen in the menu of each row, and Löschen only in the menu of a document that the person can delete. Löschen opens the confirm dialog, and the confirm calls the delete of that document.
