---
id: "003581"
title: org.admin.integration.manage opens each page of a connection to a different system
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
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
| Link-Hosts | `/admin/link-hosts` |

The permissions `admin.paperless`, `admin.pretix`, `admin.mollie` and `admin.link_hosts` must not exist. The page of the external calendars must need its own permission `org.admin.calendar.manage` (spec 000729). No OAuth scope must carry one of the two permissions, so no agent token changes a connection.

Reason: Each of these pages holds an address or a token of a different system, and the same person sets them. Four keys for one job made the role matrix longer. The external calendars hold no token, and persons who set them must not reach the payment and ticket systems. A token of a different system is a secret, so a person sets it in the browser.

Test: A backend unit test calls a write route of each of the four pages with `org.admin.integration.manage` and gets 200, and without it gets 403. A unit test resolves each OAuth scope and finds neither permission. A unit test finds none of the four old keys in the catalogue.
