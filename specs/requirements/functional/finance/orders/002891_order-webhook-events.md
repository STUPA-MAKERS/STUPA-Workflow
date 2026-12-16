---
id: "002891"
title: The create and the status change of a Bestellung are webhook events
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/webhooks/catalog.py
  - backend/app/modules/orders/webhook_fields.py
scope:
  - backend/app/modules/webhooks
  - backend/app/modules/orders
---

# The create and the status change of a Bestellung are webhook events

The event catalog (spec 002411) must hold the events `order.created` and `order.status_changed`. The payload fields must be the number, the Bezeichnung, the kind, the status, the status before, the Händler, the prices and the id and the title of the Antrag. The team filter and the Antragsart filter of a webhook must use the team and the type of the Antrag.

Reason: A chat or an inventory tool wants to know that goods arrived. The filters of the Antrag keep the events of one team apart.

Test: A backend unit test emits both events and checks the payload and the team filter.
