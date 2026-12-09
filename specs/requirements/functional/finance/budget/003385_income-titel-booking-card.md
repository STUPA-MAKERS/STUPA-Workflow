---
id: "003385"
title: The Kostenstelle card of a booking shows only the Ist of an income Titel
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "frontend/src/app/pages/expenses/booking-detail/booking-detail.component.spec.ts:BookingDetailComponent"
  - "frontend/src/app/pages/budget/expense-display.util.spec.ts:finance helpers"
implementation:
  - frontend/src/app/pages/budget/expense-display.util.ts
  - frontend/src/app/pages/expenses/booking-detail/booking-detail.component.ts
  - frontend/src/app/pages/expenses/booking-detail/booking-detail.component.html
scope:
  - frontend/src/app/pages/expenses/booking-detail
---

# The Kostenstelle card of a booking shows only the Ist of an income Titel

When the Kostenstelle of a booking is income in the fiscal year of the booking (spec 001260), the card "Kostenstelle" of the booking must show one value: **Ist**, the booked income minus the Rückzahlungen (spec 001261). The card must show no bar and no other value: not "Ausgegeben", "Gebunden" or "Verfügbar", and not "Ansatz" or the deviation. A Kostenstelle on the expense side stays as it is.

Reason: The card showed an income Titel with the expense figures, all 0 €. The Ist is the figure that a booking of an income Titel changes; the Haushalt page shows the Ansatz and the deviation.

Test: The page test reads the Ist of an income Titel and finds no bar and no other value.
