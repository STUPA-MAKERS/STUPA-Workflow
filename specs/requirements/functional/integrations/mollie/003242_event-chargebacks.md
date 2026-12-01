---
id: "003242"
title: A chargeback of a payment of an Event is booked on the Event
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
scope:
  - backend/app/
---
# A chargeback of a payment of an Event is booked on the Event

While the switch `Einnahmen buchen` (spec 003082) is on and the Event has its field `Einnahmen-Kostenstelle` (spec 003086), the worker must make one booking of the kind expense for each chargeback of a Mollie payment that belongs to the Event (spec 003095). The booking must have the sum of the chargeback, its date, and a link to the Event (spec 003033). Each chargeback must be booked only once. The booking must name `Mollie` as its author in the audit entry. A booking that the platform cannot make must show on the admin page `Mollie` with its cause.

Reason: pretix does not see a chargeback, so the income of the order stays booked. The money is gone from the bank, and the budget of the Event must show this.

Test: A backend unit test reads a fake chargeback of a payment of a linked pretix event and finds one expense booking on the cost centre of the Event with a link to the Event, and runs the cron again and finds no new booking.
