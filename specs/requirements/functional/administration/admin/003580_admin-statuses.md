---
id: "003580"
title: org.admin.status.manage edits each status list
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/statuses
  - frontend/src/app/pages/admin
---

# org.admin.status.manage edits each status list

The pages `Bestellzustände` and `Veranstaltungszustände` (spec 003035, 003040) must need the permission `org.admin.status.manage` (`Zustände verwalten`, EN `Manage statuses`). The permissions `admin.order_statuses` and `admin.event_statuses` must not exist. A new status list must use `org.admin.status.manage` too.

Reason: The same person configures the statuses of the Bestellungen and of the Veranstaltungen. Two keys for two short lists made the role matrix longer and gave no control that an organisation used.

Test: A backend unit test changes each of the two lists with `org.admin.status.manage` and gets 403 without it. A unit test finds none of the two old keys in the catalogue.
