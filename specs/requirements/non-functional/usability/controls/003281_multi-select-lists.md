---
id: "003281"
title: The lists with a multiple selection
kind: non-functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - frontend/src/app/pages/applications
  - frontend/src/app/pages/expenses
  - frontend/src/app/pages/invoices
scope:
  - frontend/src/app/pages
---

# The lists with a multiple selection

The Anträge, the Buchungen and the Rechnungen must have a multiple selection that works as (spec github.com/STUPA-MAKERS/ui-kit:001811) says. The Anhänge of an Antrag must have a multiple selection that starts with a long press (spec github.com/STUPA-MAKERS/ui-kit:001810), for the delete.

The actions of the Rechnungen are `Als bezahlt markieren` (for the selected open invoices) and `Löschen`. The bulk delete of the Rechnungen has the limits of the Buchungen: at most five rows, and no delete after `Alle wählen`.

Reason: The kit says how a multiple selection works; the app says which of its lists have one and which actions they offer.

Test: A unit test of each of these lists starts the selection with a long press.
