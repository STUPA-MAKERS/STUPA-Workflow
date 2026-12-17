---
id: "003086"
title: Each paid pretix order is booked automatically
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/pretix/rules.py
  - backend/app/modules/event_sales/pretix_sync.py
  - backend/app/modules/event_sales/booking.py
scope:
  - backend/app/
  - frontend/src/app/
---
# Each paid pretix order is booked automatically

An Event with a linked pretix event must have the field `Einnahmen-Kostenstelle`. Only a person who writes the Event and holds `org.finance.booking.manage` must set it. While the switch `Einnahmen buchen` (spec 003082) is on and the field is set, the worker must make one booking of the kind income for each payment of an order of the pretix event in the state `confirmed` or `refunded`: with the sum of the payment, the date of the payment, the code of the order in the text, and a link to the Event (spec 003033). Each refund of an order in the state `done` or `external` must become one more booking that takes the refunded sum off the income, with the same link. For a linked date (spec 003083), the worker must book only the orders with a position of the date, and each booking must have the share of the date (spec 003296). Each payment and each refund must be booked only once, also after a change from the whole series to its dates. When an admin sets the field later, the worker must also book the paid orders before that day. The booking must name `Pretix` as its author in the audit entry. Without the field, the platform must not book. A booking that the platform cannot make, for example in a closed fiscal year (spec 000252), must show on the admin page `Pretix` with its cause.

Reason: One booking per order links each income to the Event, so the totals of the Event (spec 000479) hold every sale, also cash. The code of the order finds the sale in pretix again. The share keeps the totals of each date true when one order buys tickets for several dates.

Test: A backend unit test reads two paid orders, one of them with a second payment, one refund in the state `external` and one payment in the state `refunded` of a linked pretix event and finds five bookings linked to the Event, and runs the cron again and finds no new booking. It reads an order with positions of two linked dates and finds one booking with its share on each of the two Events.
