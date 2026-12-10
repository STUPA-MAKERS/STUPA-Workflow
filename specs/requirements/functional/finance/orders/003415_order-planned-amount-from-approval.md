---
id: "003415"
title: A new Bestellung starts with the rest of the approved amount as planned price
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/orders/orders.util.ts
  - frontend/src/app/pages/orders/order-form.component.ts
scope:
  - frontend/src/app/pages/orders
---

# A new Bestellung starts with the rest of the approved amount as planned price

When the form of a new Bestellung knows its Antrag, the form must set the planned price to the rest of the approved amount. The rest is the approved amount of the Antrag minus the sum of its other Bestellungen (spec 002868), and at least 0. When the Antrag has no approved amount of its own, the approved amount is the requested amount. When the rest is 0, the form must leave the planned price empty.

When the person picks positions, the prefill of spec 002861 replaces the rest. When the person removes all picked positions, the form must set the rest again. The form must not change a value that the person typed. The form of an existing Bestellung must not change the planned price.

Reason: The approved amount is the price that the Gremium approved for the purchase. The rest keeps a second Bestellung of the same Antrag from a sum above the approved amount. The preferred offers of the picked positions are the more exact price for one Händler.

Test: A frontend unit test of the rest reads the approved amount, the requested amount without an approved amount, the rest after another Bestellung, and an empty value for a rest of 0. A frontend unit test of the form reads the rest, picks a position and reads the offer, removes it and reads the rest, then types a price and picks a position and reads the typed price.
