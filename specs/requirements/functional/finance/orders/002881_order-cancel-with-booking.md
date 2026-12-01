---
id: "002881"
title: The cancel of a booked Bestellung asks first
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-25
implementation:
  - frontend/src/app/pages/orders/order-detail.component.ts
scope:
  - frontend/src/app/pages/applications
  - backend/app/modules/orders
---

# The cancel of a booked Bestellung asks first

When a person sets a Bestellung with a booking to a status of the phase `void` (spec 003036), the frontend must ask with the booked amount in the text. The cancel must keep the bookings. The platform must not create a booking for the refund.

Reason: The money of a booking is spent. A refund is an income that a person books when it arrives, with its own date and amount.

Test: A frontend unit test cancels a booked Bestellung and expects the dialog. A backend test reads the bookings after the cancel.
