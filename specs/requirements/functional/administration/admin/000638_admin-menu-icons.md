---
id: "000638"
title: Each entry of the admin menu has its own icon
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-27
tests:
  - "frontend/src/app/pages/admin/admin-list/admin-pages.spec.ts:ADMIN_PAGES"
implementation:
  - frontend/src/app/pages/admin/admin-list/admin-pages.ts
scope:
  - frontend/src/app/pages/admin/admin-list
---

# Each entry of the admin menu has its own icon

No two entries of `ADMIN_PAGES` must have the same icon. An entry for a list of failures is the exception: Abgelehnte Scans and each Fehlgeschlagene Buchungen must have the icon `alert`, and no other entry must have it. Gruppen-Zuordnung has the icon `link`, Agent-Zugänge has the icon `handshake`, and Anmeldung keeps the icon `key`.

Reason: An icon that several entries share does not help to find an entry. A list of failures is one kind of page, so the same warning icon marks it in each section.

Test: `frontend/src/app/pages/admin/admin-list/admin-pages.spec.ts`: the icons of `ADMIN_PAGES` are unique, except `alert`, which only the lists of failures have.
