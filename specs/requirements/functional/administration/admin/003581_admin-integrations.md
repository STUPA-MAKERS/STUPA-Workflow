---
id: "003581"
title: org.admin.integration.manage opens each page of a connection to a different system
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin
---

# org.admin.integration.manage opens each page of a connection to a different system

These admin pages must need the permission `org.admin.integration.manage` (`Integrationen verwalten`, EN `Manage integrations`):

| Page | Address |
| --- | --- |
| Paperless | `/admin/paperless` |
| Pretix | `/admin/pretix` |
| Mollie | `/admin/mollie` |
| Kalender (the external calendars) | `/admin/calendars` |
| Link-Hosts | `/admin/link-hosts` |

The permissions `admin.paperless`, `admin.pretix`, `admin.mollie`, `admin.calendars` and `admin.link_hosts` must not exist. No OAuth scope must carry `org.admin.integration.manage`, so no agent token changes a connection.

Reason: Each of these pages holds an address or a token of a different system, and the same person sets them. Five keys for one job made the role matrix longer. A token of a different system is a secret, so a person sets it in the browser.

Test: A backend unit test calls a write route of each of the five pages with `org.admin.integration.manage` and gets 200, and without it gets 403. A unit test resolves each OAuth scope and finds `org.admin.integration.manage` in none. A unit test finds none of the five old keys in the catalogue.
