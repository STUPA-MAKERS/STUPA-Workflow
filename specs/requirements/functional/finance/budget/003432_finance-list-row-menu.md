---
id: "003432"
title: Each row of the Buchungen and Rechnungen has the menu of its detail
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/pages/expenses
  - frontend/src/app/pages/invoices
  - backend/app/modules/budget
scope:
  - frontend/src/app/pages/expenses
  - frontend/src/app/pages/invoices
  - backend/app/modules/budget
---

# Each row of the Buchungen and Rechnungen has the menu of its detail

Each row of a booking, a transfer and an invoice must have a ⋮ menu (spec github.com/STUPA-MAKERS/ui-kit:003405). The entries of a row come from the same function as the actions of its detail.

A row of a booking on the page Buchungen has these entries, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Duplizieren | The person has `org.finance.booking.manage` | Opens the form of a new booking with the values of this booking, as in the detail. |
| Unterbuchung hinzufügen | The person has `org.finance.booking.manage` and the fiscal year of the booking is not closed | Opens the form of a new sub-booking, as in the detail. |
| Beleg öffnen | The booking has an invoice with a file | Opens the file of the invoice in the file viewer, as in the detail. |
| Löschen | The person has `org.finance.booking.manage` and the fiscal year of the booking is not closed | Asks with the dialog of the detail, then deletes the booking. |

A row of a transfer on the tab Umbuchungen has the entry Löschen. It shows when the person has `org.finance.booking.manage` and the fiscal year is not closed. It asks with the dialog of the detail.

A row of an invoice on the page Rechnungen has these entries, in this order:

| Entry | Shown when | What it does |
| --- | --- | --- |
| Als bezahlt markieren | The person has `org.finance.invoice.manage` (spec 003582), and the invoice is open | Marks the invoice as paid, like the main button of the detail. |
| Buchung anlegen | The person has `org.finance.booking.manage` | Opens the dialog "Neue Buchung" with this invoice (spec 001292). |
| Beleg öffnen | The invoice has a file | Opens the file in the file viewer. |
| Löschen | The person has `org.finance.invoice.manage` | Asks with the dialog of the detail, then deletes the invoice. |

In the detail of an invoice, "Als bezahlt markieren" stays the main button, and "Beleg öffnen" stays the button in the head of a wide screen.

"Bearbeiten" leaves the rows of the bookings, the transfers and the invoices. "Rechnung ansehen" leaves the row of a booking. A swipe to the right on a booking row does nothing, because the swipe takes "Bearbeiten" from the row menu. The long press and the swipe to the left still start the selection (spec github.com/STUPA-MAKERS/ui-kit:000211).

Each booking in the answer of `GET /api/expenses` must have the field `invoiceFileName`. It holds the file name of the linked invoice, and it is null when the booking has no invoice or the invoice has no file.

After an entry from a row, the list must show the new state. An open detail of that element must load again, or close after a delete.

Reason: The rule of the ui-kit puts the actions of the detail that act on the whole element on its row. The rows of the Buchungen and Rechnungen had entries that their detail did not have, and the owner chose that "Bearbeiten" leaves the rows.

Test: A unit test of each page compares the entries of a row with the actions of its detail, for a person with the rights and for a person without them. It covers a booking with and without an invoice file, a closed fiscal year, and an open and a paid invoice. A backend test checks `invoiceFileName` in the list.
