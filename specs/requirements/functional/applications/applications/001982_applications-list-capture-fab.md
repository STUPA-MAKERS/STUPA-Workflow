---
id: "001982"
title: The Anträge list has only the FAB Antrag erfassen
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "frontend/src/app/pages/applications/applications-list.component.spec.ts:ApplicationsListComponent"
implementation:
  - frontend/src/app/pages/applications/applications-list.component.html
scope:
  - frontend/src/app/pages/applications
---

# The Anträge list has only the FAB Antrag erfassen

The Anträge list must not show a FAB "Antrag stellen"; a person files an Antrag through the tab "Antrag stellen" (spec 003453). A holder of `org.application.create_on_behalf` must see the FAB "Antrag erfassen" (spec 000122) at the bottom end of the list, with the icon `form` and the accent surface, on every width. A person without this permission sees no FAB on the list. While the capture form is open, the page must not show the FAB.

Reason: The tab "Antrag stellen" takes the place of the second FAB. The icon `fileplus` now marks that tab, so "Antrag erfassen" takes the icon `form`.

Test: `applications-list.component.spec.ts` shows the FAB "Antrag erfassen" with the icon `form` for a holder of `org.application.create_on_behalf`, no FAB for another person, and no FAB "Antrag stellen".
