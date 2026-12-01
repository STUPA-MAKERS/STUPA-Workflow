---
id: "003094"
title: The worker reads the Mollie payments
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/mollie/client.py
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/worker/event_sales.py
scope:
  - backend/app/
  - frontend/src/app/
  - backend/worker
---
# The worker reads the Mollie payments

A worker cron must read the new payments, refunds, chargebacks and settlements of the Mollie account every hour. The platform must not receive webhooks from Mollie. The read must have the parts payments, refunds, chargebacks, settlements and fees. A failed part must keep its stored data, must not stop the other parts, and must show its cause on the admin page. The admin page must show the time of the last read that worked.

Reason: The data in Mollie changes slowly, and the settlement comes days after the payment. A read by the worker needs no public route.

Test: A backend unit test runs the cron with a fake Mollie and reads the new payments, runs it a second time and reads no duplicate, and runs it with a fake Mollie that refuses the balances and still reads the payments.
