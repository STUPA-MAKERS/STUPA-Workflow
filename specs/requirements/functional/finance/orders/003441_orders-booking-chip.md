---
id: "003441"
title: The page Bestellungen filters by the booking state
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/orders/orders-page.component.ts
  - backend/app/modules/orders/listing.py
scope:
  - frontend/src/app/pages
  - backend/app/modules/orders
---

# The page Bestellungen filters by the booking state

The page `Bestellungen` must have the chip `Abrechnung` after the chip `Status` (spec 003440), with the values `Nicht verbucht` and `Verbucht` and no value picked at the start. The price of a Bestellung is the real price, else the planned price. `Verbucht` must hold a Bestellung whose bookings are at least its price, and a Bestellung without a price that has a booking. `Nicht verbucht` must hold each other Bestellung. The marks of the invoice and of the booked amount must stay on the row and in the detail. The chip must not show a count.

Reason: The booking state comes from the bookings, not from a choice of a person, so it is not a status. A chip of its own answers the question "what is not booked yet" and keeps the chip `Status` free of rules on money.

Test: A backend unit test puts a Bestellung with a part booking and one without a price and without a booking into `Nicht verbucht`, and one with a full booking and one without a price and with a booking into `Verbucht`.
