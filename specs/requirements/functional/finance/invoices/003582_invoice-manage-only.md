---
id: "003582"
title: The write of an invoice needs invoice.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003015"
implementation: null
scope:
  - backend/app/modules/budget
  - frontend/src/app/pages/budget
---

# The write of an invoice needs invoice.manage

The create, the change, the delete and the file upload of an invoice, the ZUGFeRD import included, must need the permission `invoice.manage`. The permission `budget.book` must not give a write of an invoice. `invoice.manage` must give no read: the read of the invoices keeps its own permissions. It must give no booking, so "Buchung anlegen" of an invoice still needs `budget.book`. The migration must give `invoice.manage` to each role that holds `budget.book` (spec 003562).

Reason: One key for one right: who keeps the invoices shows in one column of the role matrix. The person who collects and enters the invoices is not always the person who books. The grant of the migration keeps the rights of each role of today.

Test: A backend test per write route of the invoices accepts a person with `invoice.manage` and answers 403 for a person with only `budget.book`. A backend test refuses the create of a booking with `invoice.manage` alone. A migration test gives a role `budget.book`, runs the migration and finds `invoice.manage` in the role.
