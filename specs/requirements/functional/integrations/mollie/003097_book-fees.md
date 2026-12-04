---
id: "003097"
title: The Mollie fees are one booking per settlement
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/app/modules/event_sales/booking.py
scope:
  - backend/app/
  - frontend/src/app/
---
# The Mollie fees are one booking per settlement

The admin page `Mollie` must have the field `Gebühren-Kostenstelle`. While the switch `Einnahmen buchen` (spec 003082) is on and the field is set, the worker must make one booking of the kind expense for each Mollie settlement with the sum of the Mollie fees of the settlement, the date of the settlement and its reference in the text. The booking must link each Event that has a payment in the settlement (spec 003095). The fee of a payment of several Events must be split by the shares of their dates (spec 003296). The sum of the booking must equal the costs of the settlement. When the fees of the Events are more than the costs, the platform must not book the settlement. Each settlement must be booked only once. The booking must name `Mollie` as its author in the audit entry. The income must stay the bookings of the orders (spec 003086). A booking that the platform cannot make must show on the admin page `Mollie` with its cause.

Reason: Mollie takes its fees once per settlement, so one booking matches the bank statement.
The income per order and the fees per settlement are separate, so no sum is booked twice.

Test: A backend unit test reads a fake settlement with payments of two Events and finds one expense booking with the fees linked to both Events, runs the cron again and finds no new booking, and finds no booking for a settlement whose Event fees are more than its costs. It reads a payment of an order with positions of two linked dates and finds its fee split on the two Events.
