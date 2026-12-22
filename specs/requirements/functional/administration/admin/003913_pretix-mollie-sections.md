---
id: "003913"
title: "The sections pretix and Mollie have the pages Einstellungen and Fehlgeschlagene Buchungen"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "frontend/src/app/pages/admin/sales-failed/sales-failed.component.spec.ts:SalesFailedComponent (spec 003913)"
implementation:
  - frontend/src/app/pages/admin/sales-failed/sales-failed.component.ts
  - frontend/src/app/pages/admin/sales-admin.ts
scope:
  - frontend/src/app/
---

# The sections pretix and Mollie have the pages Einstellungen and Fehlgeschlagene Buchungen

The list of the administration must have the section "pretix" directly after the section "Paperless" (spec 003912), and the section "Mollie" directly after "pretix". Each section takes the place of the entry of the same name and shows only while its feature (`pretix`, `mollie`) is on. Each section must hold these entries in this order:

| Section | Entry | Address | Page |
| --- | --- | --- | --- |
| pretix | Einstellungen | `/admin/pretix` | The connection (spec 003080), the switches of the parts (spec 003082), the booking texts (spec 003243) and the test of the connection |
| pretix | Fehlgeschlagene Buchungen | `/admin/pretix/failed` | The list of the bookings of pretix that failed |
| Mollie | Einstellungen | `/admin/mollie` | The connection (spec 003092), the cost centres (spec 003251), the state of the reads (spec 003094), the booking texts and the test of the connection |
| Mollie | Fehlgeschlagene Buchungen | `/admin/mollie/failed` | The list of the bookings of Mollie that failed |

The entries of "pretix" must need the permission `admin.pretix`, and the entries of "Mollie" the permission `admin.mollie`. The entry "Fehlgeschlagene Buchungen" must always show, and its page must show the empty state while no booking failed.

Reason: Each page held its settings and a list that grows (spec 003910). An entry that shows and goes away with the failures is not a clear pattern.

Test: A frontend unit test opens `/admin` with `admin.pretix` and `admin.mollie` and finds the two sections after "Paperless" with two entries each. It finds the failed bookings only on the two `failed` addresses, and the empty state without a failure.
