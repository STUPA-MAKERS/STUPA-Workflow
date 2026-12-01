---
id: "003241"
title: The pretix and Mollie bookings take only amounts in euro
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/app/modules/event_sales/pretix_sync.py
scope:
  - backend/app/
---
# The pretix and Mollie bookings take only amounts in euro

The worker must book an amount of pretix or Mollie only when its currency is `EUR`, the currency of the budget. An amount in a different currency must not become a booking and must show on the admin page `Pretix` or `Mollie` with the cause `currency`.

Reason: The budget holds euro only. A sum in a different currency booked as euro puts a wrong value in the budget.

Test: A backend unit test reads a paid fake Mollie payment in `CHF` without pretix metadata and finds no booking and one failure with the cause `currency`.
