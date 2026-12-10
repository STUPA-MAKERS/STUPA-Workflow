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

Each row of the list on the page Dokumente must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405) with these entries, from the same function as the actions of the detail:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Herunterladen | Always | Downloads the PDF of the current version of the document (spec 003309). |
| Löschen | The person can delete the document (spec 003359) | Opens the confirm dialog of the detail. After the delete, the row leaves the list, and an open detail of the document closes. |

The actions Öffnen and Umbenennen of the detail stay out of the row menu (spec github.com/STUPA-MAKERS/ui-kit:001981, github.com/STUPA-MAKERS/ui-kit:003405).

Reason: Herunterladen and Löschen are the actions of the detail that act on the whole document and need no open detail.

Test: A unit test of the page finds Herunterladen in the menu of each row, and Löschen only in the menu of a document that the person can delete; the entries equal the matching actions of the detail. Löschen opens the confirm dialog, and the confirm calls the delete of that document.
