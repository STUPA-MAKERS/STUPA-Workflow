---
id: "003495"
title: The navigation of a signed-in person has no group Öffentlich
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
replaces:
  - "001303"
implementation:
  - frontend/src/app/layout/nav.service.ts
  - frontend/src/app/layout/shell.component.ts
scope:
  - frontend/src/app/layout
---

# The navigation of a signed-in person has no group Öffentlich

For a signed-in person, the navigation must not show the group "Öffentlich" and must not link the public pages "Protokolle", "Beschlüsse" and "Kalender", in the rail and in "Mehr". The public pages stay open at their addresses.

Reason: A signed-in person works with the internal pages, and the group took room in the navigation.

Test: `nav.service.spec.ts` shows no public page and no group "Öffentlich" for a signed-in person.
