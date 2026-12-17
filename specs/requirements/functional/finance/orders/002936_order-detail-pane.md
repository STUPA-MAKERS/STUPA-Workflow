---
id: "002936"
title: The detail of a Bestellung shows all of it in one pane
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/pages/orders/order-detail.component.ts
  - frontend/src/app/pages/orders/order-address.guard.ts
scope:
  - frontend/src/app/pages
---

# The detail of a Bestellung shows all of it in one pane

The detail of a Bestellung on the page "Bestellungen" must show, in this order: the Bezeichnung with the number, the marks of (spec 002880) and, only for a person without `org.finance.order.manage`, the status; the actions of (spec 002870); the fields of (spec 002851) with the planned price, the real price and their difference in euro with its sign; the positions of the Antrag that the Bestellung covers; the sum line of (spec 002868); the files (spec 002871); the list "Verknüpft" (spec 002889); the comments of the Antrag (spec 002935). The detail must not be a dialog.

Reason: A person who works on a purchase needs its price, its papers and its relations at one look. A dialog covers the list and shows only a part.

Test: A frontend unit test opens the detail of a Bestellung with 100,00 € planned and 112,50 € real and reads the fields, "+12,50 €", the sum line and the sections in their order.
