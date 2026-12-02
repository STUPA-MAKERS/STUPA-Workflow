---
id: "003250"
title: The platform reads only live Mollie payments
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/mollie/client.py
scope:
  - backend/app/
---
# The platform reads only live Mollie payments

The platform must keep and book only Mollie payments whose value `mode` is `live`. A payment in the mode `test`, and each refund and chargeback of it, must not count in the money of an Event (spec 003096) and must not become a booking (spec 003097, 003103).

Reason: A test payment moves no money. pretix creates Mollie payments in test mode for its test orders, and a test payment in the budget makes the numbers wrong.

Test: A backend unit test reads a fake Mollie with a paid live payment and a paid test payment and finds only the first in the money of the Event and in the bookings.
