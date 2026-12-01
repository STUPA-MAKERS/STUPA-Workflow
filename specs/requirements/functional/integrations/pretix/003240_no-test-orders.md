---
id: "003240"
title: The platform ignores the test orders of pretix
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/pretix/client.py
scope:
  - backend/app/
---
# The platform ignores the test orders of pretix

The platform must read only the orders of pretix whose value `testmode` is false. An order in test mode must not count in the sales (spec 003084) and must not become a booking (spec 003086).

Reason: An order in test mode moves no money. A test order in the sales or in the budget makes the numbers of an Event wrong.

Test: A backend unit test reads a fake pretix with a paid order and a paid test order and finds only the first in the sales and in the bookings.
