---
id: "002884"
title: The segments of the page Bestellungen follow the kinds of the statuses
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - frontend/src/app/pages/orders/orders-page.component.ts
  - backend/app/modules/orders/listing.py
scope:
  - frontend/src/app/pages
  - backend/app/modules/orders
---

# The segments of the page Bestellungen follow the kinds of the statuses

The page "Bestellungen" must have these segments in this order: "Ohne Bestellung" (spec 002934), "Offen" (a status of the kind `open`, (spec 003036)), "Geliefert" and "Erledigt". The price of a Bestellung is the real price, else the planned price. "Geliefert" must hold a Bestellung in a status of the kind `done` whose booked amount is below its price, and one without a price and without a booking. "Erledigt" must hold a Bestellung in a status of the kind `void`, one in a status of the kind `done` that is booked in full, and one in a status of the kind `done` without a price and with a booking. The code must read the kind only, never a status key (spec 003036). A segment must not show a count.

Reason: The segments follow the work: start the purchase, wait for the delivery, book the delivery, done. A Bestellung without a price usually waits for its invoice, so it must stay visible until a person books it. A count at a selector is not allowed on the platform.

Test: A backend unit test puts a Bestellung of the kind `done` with a part booking and one without a price into "Geliefert", and one with a full booking and one without a price and with a booking into "Erledigt".
