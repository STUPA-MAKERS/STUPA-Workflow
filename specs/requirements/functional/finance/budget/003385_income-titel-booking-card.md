---
id: "003385"
title: The Kostenstelle card of a booking shows an income Titel by Ansatz and Ist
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

# The Kostenstelle card of a booking shows an income Titel by Ansatz and Ist

When the Kostenstelle of a booking is income in the fiscal year of the booking (spec 001260), the card "Kostenstelle" of the booking must show the same figures as the Haushalt page:

- The bar shows `Ist / Ansatz`, full at 100 % and above, with the label "Ist: {actual} von {planned} ({percent} % erreicht)" (spec 001263).
- Three values: **Ansatz**, **Ist** (spec 001261) and **Mehreinnahmen** or **Mindereinnahmen** (`Ist − Ansatz`; "Abweichung" at 0). A negative deviation has the error colour.

The card must not show "Ausgegeben", "Gebunden" or "Verfügbar" for such a Kostenstelle. A Kostenstelle on the expense side stays as it is.

Reason: The card showed an income Titel with the expense figures, all 0 €, while the Haushalt page shows Ansatz and Ist. The same Titel must read the same in each place.

Test: The page test reads the bar label, the three values and the label of the deviation of an income Titel, with and without an Ansatz.
