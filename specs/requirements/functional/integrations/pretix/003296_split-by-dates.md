---
id: "003296"
title: An order of several dates is split by the prices of its positions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/app/modules/event_sales/pretix_sync.py
  - backend/app/modules/event_sales/sales.py
  - backend/app/modules/pretix/rules.py
  - backend/app/modules/pretix/shares.py
scope:
  - backend/app/
---
# An order of several dates is split by the prices of its positions

When an order of a series has positions of several dates, the platform must split each payment, each refund, the sum of the order and the Mollie fee of each of its payments among the dates. The share of a date must be the sum of the prices of the positions of the date, divided by the sum of the prices of all positions of the order. Cancelled positions must count too. When all positions have the price 0, the share must follow the number of positions. Each share must be rounded to the cent. The rest of the rounding must go to the date with the largest share, and of two equal shares to the earlier date. The platform must not book or show the share of a date that no Event links.

Reason: One order can buy tickets for several dates, and each date is often an Event of its own. The prices of the positions tell which money belongs to which date. A cancelled position counts, because its refund belongs to its date.

Test: A backend unit test splits a payment of 10.00 for an order with positions of 6.00 and 4.00 on two dates and finds 6.00 and 4.00, splits 10.00 for three positions of 0 on two dates and finds 6.67 and 3.33, and finds no share for a date without an Event.
