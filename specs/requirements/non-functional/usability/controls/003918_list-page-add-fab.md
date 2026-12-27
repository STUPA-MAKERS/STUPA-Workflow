---
id: "003918"
title: "A page of the administration that is one list adds with a FAB"
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-27
tests:
  - "frontend/src/app/pages/admin/documents/documents-admin.component.spec.ts:DocumentsAdminComponent"
  - "frontend/src/app/pages/admin/link-hosts/link-hosts.component.spec.ts:LinkHostsComponent"
  - "frontend/src/app/pages/admin/statuses/statuses.component.spec.ts:AdminStatusesComponent"
implementation:
  - frontend/src/app/pages/admin/documents/documents-admin.component.ts
  - frontend/src/app/pages/admin/link-hosts/link-hosts.component.ts
  - frontend/src/app/pages/admin/statuses/statuses.component.ts
scope:
  - frontend/src/app/pages/admin
---

# A page of the administration that is one list adds with a FAB

A page of the administration that is one list (spec 003910) must add an entry with a FAB. The page must have no add row, no dashed row and no add field below the list. These pages must have these FABs:

| Page | FAB | Action |
| --- | --- | --- |
| Formulare | Formular anlegen | Opens the editor of a new form |
| Link-Hosts | Host hinzufügen | Opens a dialog with the field Host. Hinzufügen saves the list with the new host at once |
| Bestellzustände, Veranstaltungszustände | Zustand hinzufügen | Opens a dialog with the fields Name, Phase and Farbe. Hinzufügen saves the list with the new status at the end at once |

On Link-Hosts the remove of a host must also save the list at once, and the page must have no save button. While the page Bestellzustände or Veranstaltungszustände has changes that are not saved, its save button takes the place of the FAB. A list inside an editor keeps its add button.

Reason: The FAB is the one place where a person adds to a list, as on the pages Sprachen and Antragsarten. A page has one FAB, so a list inside an editor cannot have its own.

Test: A frontend unit test finds the FAB on each page and no add row. It adds a host and a status through the dialog and checks that the page saved at once.
