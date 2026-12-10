---
id: "003416"
title: A new Bestellung starts with the title of its Antrag as Bezeichnung
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/orders/order-form.component.ts
scope:
  - frontend/src/app/pages/orders
---

# A new Bestellung starts with the title of its Antrag as Bezeichnung

When the form of a new Bestellung knows its Antrag, the form must set the Bezeichnung to the title of the Antrag, cut to 200 characters. When the person picks another Antrag in the form, the form must set the title of that Antrag. The form must not change a Bezeichnung that the person typed. The form of an existing Bestellung must not change the Bezeichnung. A Bestellung without an Antrag starts with an empty Bezeichnung.

Reason: A Bestellung mostly buys what its Antrag names. The prefill saves the copy by hand, and the person can change it.

Test: A frontend unit test opens the form with an Antrag and reads its title, picks another Antrag and reads that title, then types a Bezeichnung, picks a third Antrag and reads the typed value.
