---
id: "003284"
title: The lists with a multiple selection
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - frontend/src/app/pages/applications
  - frontend/src/app/pages/expenses
  - frontend/src/app/pages/invoices
  - frontend/src/app/pages/orders
  - frontend/src/app/pages/events
  - frontend/src/app/pages/documents
scope:
  - frontend/src/app/pages
---

# The lists with a multiple selection

The Anträge, the Buchungen, the Rechnungen, the Bestellungen, the Veranstaltungen and the Dokumente must have a multiple selection that works as (spec github.com/STUPA-MAKERS/ui-kit:001811) says. The Anhänge of an Antrag must have a multiple selection that starts with a long press (spec github.com/STUPA-MAKERS/ui-kit:001810), for the delete.

The actions of the Rechnungen are `Als bezahlt markieren` (for the selected open invoices) and `Löschen`. The bulk delete of the Rechnungen has the limits of the Buchungen: at most five rows, and no delete after `Alle wählen`.

The actions of the Bestellungen and of the Veranstaltungen are `Status setzen` (one status of the list of the page for all selected rows) and `Löschen`. Their bulk delete has the same limits.

The actions of the Dokumente are `Herunterladen` (one ZIP file, (spec 003402)) and `Löschen`. Their bulk delete has the same limits. `Löschen` must be disabled while the selection holds a document that the person cannot delete.

Reason: The kit says how a multiple selection works; the app says which of its lists have one and which actions they offer.

Test: A unit test of each of these lists starts the selection with a long press.
