---
id: "002620"
title: Benutzer and Teams have no link to the tab Zuordnungen
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "frontend/src/app/pages/admin/users/users.component.spec.ts:UsersComponent"
  - "frontend/src/app/pages/admin/committees/gremien.component.spec.ts:AdminGremienComponent"
  - "frontend/src/app/pages/admin/committees/gremium-members.component.spec.ts:GremiumMembersComponent"
implementation:
  - frontend/src/app/pages/admin/users/users.component.html
  - frontend/src/app/pages/admin/committees/gremien.component.html
  - frontend/src/app/pages/admin/committees/gremium-members.component.html
scope:
  - frontend/src/app/pages/admin/users
  - frontend/src/app/pages/admin/committees
---

# Benutzer and Teams have no link to the tab Zuordnungen

The pages Verwaltung › Benutzer and Verwaltung › Teams must not show a note row with a link to the tab "Zuordnungen" of the admin area "Rollen" (spec 003528).

Reason: The Verwaltung menu already leads to the area "Rollen". A second way in on top of the page takes a row and adds nothing.

Test: The unit tests of the two pages find no link to the tab "Zuordnungen".
