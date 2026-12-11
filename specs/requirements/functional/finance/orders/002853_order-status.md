---
id: "002853"
title: A Bestellung has a status of its status list
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - backend/app/modules/orders/rules.py
  - backend/app/modules/orders/service.py
scope:
  - backend/app/modules/orders
---

# A Bestellung has a status of its status list

The status of a Bestellung must be one status of the list of the Bestellungen (spec 003035). A person must be able to set each status from each other status. The status must not say if an invoice or a booking exists.

Reason: The status tells where the goods are. The invoice and the booking are their own elements, and a status that repeats them can contradict them. A wrong delivery report must be easy to take back. The order date and the delivery date are fields that a person fills, and the timeline of the Bestellung shows when its status changed.

Test: A backend unit test sets each status from each other status and refuses a key that is not in the list.
