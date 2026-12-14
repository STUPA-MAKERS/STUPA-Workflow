---
id: "003453"
title: The navigation has the tab Antrag stellen
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "frontend/src/app/layout/nav.service.spec.ts:NavService"
implementation:
  - frontend/src/app/layout/nav.service.ts
scope:
  - frontend/src/app/layout
---

# The navigation has the tab Antrag stellen

The navigation must show the tab "Antrag stellen" to every signed-in person. The tab must open `/apply` and must show the icon `fileplus`. On the rail it must stand directly after the tab "Anträge". On the phone it must stand in the menu "Mehr"; the bar at the bottom keeps its entries. The step "Antragsart wählen" offers the Antragsarten of spec 003451. When the list is empty, the step shows the empty state of the kit and no text of its own.

Reason: A signed-in person files an Antrag from the navigation, in the same place as every other task, and no longer from a button of the Anträge list.

Test: `nav.service.spec.ts` shows the tab for a signed-in person without permissions, after "Anträge" on the rail and not in the bar at the bottom.
