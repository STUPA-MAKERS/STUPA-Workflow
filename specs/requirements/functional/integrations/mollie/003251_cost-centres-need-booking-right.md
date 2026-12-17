---
id: "003251"
title: The cost centres of the page Mollie need org.finance.booking.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/mollie/connection.py
scope:
  - backend/app/
  - frontend/src/app/
---
# The cost centres of the page Mollie need org.finance.booking.manage

A save of the admin page `Mollie` that changes the field `Gebühren-Kostenstelle` (spec 003097) or the field `Kostenstelle für Zahlungen ohne Veranstaltung` (spec 003103) must need the permission `org.finance.booking.manage` in addition to `org.admin.integration.manage`, else 403 `budget_book_required`. A save must refuse a cost centre that does not exist with 422 `budget_not_found`. Without `org.finance.booking.manage` the page must show both fields read-only.

Reason: The worker books money on these cost centres without a person. The field `Einnahmen-Kostenstelle` of an Event already needs `org.finance.booking.manage` (spec 003086), so the right to steer automatic bookings must not come with the admin right of the connection alone.

Test: A backend unit test saves a changed `Gebühren-Kostenstelle` with `org.admin.integration.manage` but without `org.finance.booking.manage` and expects 403, saves an unknown cost centre with both and expects 422, and saves the texts alone without `org.finance.booking.manage` and expects 200.
