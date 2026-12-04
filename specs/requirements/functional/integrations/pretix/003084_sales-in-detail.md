---
id: "003084"
title: The detail of an Event shows the pretix sales
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
implementation:
  - backend/app/modules/event_sales/pretix_sync.py
  - backend/app/modules/event_sales/sales.py
  - backend/app/modules/pretix/rules.py
  - frontend/src/app/pages/events/event-sales.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---
# The detail of an Event shows the pretix sales

The detail of an Event with a linked pretix event must have the section `Verkauf`. It must show for each product the number of paid, pending and cancelled positions, the sum of the paid orders, the sum of the refunds and the free places of each quota, and the time of the last read (spec 003085). A cancelled position of an order that is not cancelled must count as cancelled. For a linked date (spec 003083), the section must count only the positions of that date and show only the quotas of that date, and the sums must be the shares of the date (spec 003296). Each person who reads the Event must see the section. The section must show only these sums and numbers (spec 003088).

Reason: The people who plan an Event need the number of guests and the money in one place, and they must not need an account in pretix for it. The Event of a date must not show the guests and the money of the other dates.

Test: A frontend unit test opens an Event with sales and reads the products, the sums and the time of the last read. A backend unit test builds the sales of a date from orders with positions of two dates and a cancelled position, and finds only the positions, quotas and shares of the date.
