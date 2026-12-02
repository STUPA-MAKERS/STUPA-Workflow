---
id: "003242"
title: A chargeback of a payment of an Event is booked once, through pretix
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
scope:
  - backend/app/
---
# A chargeback of a payment of an Event is booked once, through pretix

The worker must not make a booking from Mollie for a chargeback of a Mollie payment that belongs to an Event (spec 003095). The pretix payment provider for Mollie records each such chargeback as a refund of the order in the state `external`, and the platform books that refund on the Event (spec 003086).

Reason: The Mollie plugin of pretix creates an external refund for each chargeback. A second booking from Mollie would take the same money off the Event twice.

Test: A backend unit test reads a fake chargeback of a payment of a linked pretix event and the external refund of its order in pretix, and finds exactly one expense booking on the Event.
