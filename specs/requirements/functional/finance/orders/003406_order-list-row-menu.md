---
id: "003406"
title: Each row of the Bestellungen has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/pages/orders
scope:
  - frontend/src/app/pages/orders
---

# Each row of the Bestellungen has the menu of its detail

Each row of a Bestellung on the page Bestellungen must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). Its entries come from the same function as the actions of the detail (spec 002870), in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Rechnung verknüpfen | The person has `org.finance.order.manage` and a right of the budget | Opens the same picker of an invoice as the detail. |
| Verknüpfung mit der Rechnung lösen | The person has `org.finance.order.manage` and the Bestellung has an invoice | Ends the link to the invoice, as in the detail. |
| Rechnung anlegen | The person has `org.finance.order.manage` and `org.finance.invoice.manage` (spec 003582) | Opens the form of a new invoice for the Bestellung. |
| Buchung anlegen | The person has `org.finance.order.manage` and `org.finance.booking.manage` | Opens the form of a new booking for the Bestellung. |
| Löschen | The person has `org.finance.order.manage` | Asks with the dialog of the detail, then deletes the Bestellung. |

"Bearbeiten" stays out of the row menu (spec github.com/STUPA-MAKERS/ui-kit:003405). After an action from a row, the list must read its rows again. An open detail of the Bestellung must load again, or close after a delete.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole Bestellung on its row.

Test: A unit test of the page compares the entries of a row with the actions of the detail. It does so with and without `org.finance.booking.manage`, with and without `org.finance.invoice.manage` and with and without an invoice. Löschen asks first and then deletes.
