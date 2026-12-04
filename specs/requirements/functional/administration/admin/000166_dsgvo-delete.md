---
id: "000166"
title: A privacy erasure starts from Benutzer
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-06
replaces:
  - "000422"
implementation:
  - frontend/src/app/pages/admin/users/users.component.ts
  - frontend/src/app/pages/admin/privacy/privacy.component.ts
scope:
  - backend/app/modules/admin
  - frontend/src/app/pages/admin
  - backend/app/modules/privacy
---

# A privacy erasure starts from Benutzer

Verwaltung → Benutzer must have the row action "Konto löschen (DSGVO)". The privacy page must have a person picker with name and e-mail search.
