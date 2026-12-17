---
id: "003104"
title: The pages Buchungen and Veranstaltungen fetch the pretix and Mollie data on demand
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/event_sales/sync.py
  - backend/app/modules/event_sales/mollie_sync.py
  - backend/app/modules/event_sales/router.py
  - frontend/src/app/shared/sales-sync.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# The pages Buchungen and Veranstaltungen fetch the pretix and Mollie data on demand

The ⋮ menu of the page `Buchungen` and of the page `Veranstaltungen` must have the action `Daten abrufen`. It must start at once the read of each integration that is on and configured (pretix: (spec 003085), (spec 003086); Mollie: (spec 003094), (spec 003097), (spec 003103)), and must show the result when the run ends: the number of new bookings and each failure with its cause. The result must not name a payment that waits for the link of its pretix event (cause `pretix_event_unlinked`, spec 003103); such a payment must show only on the admin page `Mollie`. The action on `Buchungen` must need `org.finance.booking.manage`, the action on `Veranstaltungen` must need the write right on an Event. The action of the detail of an Event (spec 003085) must also read the Mollie payments of that Event. A run must not start while a run is in progress, and the API must then answer 409 `sync_running`. The action `Daten abrufen` and the action `Aktualisieren` must start at most one run per minute together, else the API must answer 429 `refresh_too_soon`. The action must show only while at least one of the two integrations has its feature on (spec 003081, 003093) and a connection with an address and a token, and it must read only these integrations.

Reason: The worker reads on a timer. After a sale or a settlement, a person wants the bookings now and must not wait for the next run. A payment of an old pretix event can wait for its link forever, so the result would name it in each run.

Test: A backend unit test starts the run as a person with `org.finance.booking.manage` and reads a new booking, gets 403 without the permission, gets 409 for a second run during a run, gets 429 for a second run within one minute, and reads no failure with the cause `pretix_event_unlinked` in the result.
