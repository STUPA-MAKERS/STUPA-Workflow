---
id: "003582"
title: The write of an invoice needs org.finance.invoice.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "003015"
implementation: null
scope:
  - backend/app/modules/budget
  - frontend/src/app/pages/budget
---

# The write of an invoice needs org.finance.invoice.manage

The create, the change, the delete and the file upload of an invoice, the ZUGFeRD import included, must need the permission `org.finance.invoice.manage`. The permission `org.finance.booking.manage` must not give a write of an invoice. `org.finance.invoice.manage` must give no read: the read of the invoices keeps its own permissions. It must give no booking, so "Buchung anlegen" of an invoice still needs `org.finance.booking.manage`. The migration must give `org.finance.invoice.manage` to each role that holds `org.finance.booking.manage` (spec 003562).

Reason: One key for one right: who keeps the invoices shows in one column of the role matrix. The person who collects and enters the invoices is not always the person who books. The grant of the migration keeps the rights of each role of today.

Test: A backend test per write route of the invoices accepts a person with `org.finance.invoice.manage` and answers 403 for a person with only `org.finance.booking.manage`. A backend test refuses the create of a booking with `org.finance.invoice.manage` alone. A migration test gives a role `org.finance.booking.manage`, runs the migration and finds `org.finance.invoice.manage` in the role.
