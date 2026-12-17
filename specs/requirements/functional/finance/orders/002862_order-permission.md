---
id: "002862"
title: The write of a Bestellung needs org.finance.order.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/shared/permissions.py
  - backend/app/modules/orders/router.py
scope:
  - backend/app/modules/orders
  - backend/app/shared
---

# The write of a Bestellung needs org.finance.order.manage

The create, the change, the status change and the delete of a Bestellung must need the permission `org.finance.order.manage`. The permission must be in the role matrix with the name "Bestellungen verwalten". No other permission must give the write of a Bestellung.

Reason: The persons who order are not always the persons who work on an Antrag or who book. An own permission lets a role order without the right to book.

Test: A backend test per write route answers 403 for a person with `org.application.edit` and `org.finance.booking.manage` and without `org.finance.order.manage`.
