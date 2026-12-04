---
id: "003095"
title: A Mollie payment belongs to the Event of its pretix shop
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-04
implementation:
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/app/modules/event_sales/sales.py
  - backend/app/modules/mollie/client.py
scope:
  - backend/app/
  - frontend/src/app/
---
# A Mollie payment belongs to the Event of its pretix shop

The platform must assign a Mollie payment to an Event when the metadata of the payment names the organizer and the pretix event that the Event links (spec 003083). When the Events link dates of the series, the platform must find the dates by the code of the order in the metadata and the positions of that order in pretix. The payment must then belong to each Event of a date of the order, with the share of the date (spec 003296). A payment without such metadata must not belong to an Event and is booked by (spec 003103). The platform must not assign a payment by its amount, its date or its text.

Reason: The pretix payment provider for Mollie writes the organizer, the event and the code of the order into each payment. A rule from the metadata and the order alone is exact, and a guess by amount or text can put money on the wrong Event.

Test: A backend unit test reads two fake payments, one with the metadata of a linked pretix event and one without, and finds only the first at the Event. It reads a payment of an order with positions of two linked dates and finds its share at each of the two Events.
