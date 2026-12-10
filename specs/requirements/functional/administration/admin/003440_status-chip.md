---
id: "003440"
title: The chip Status of a list shows the statuses of its status list
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
replaces:
  - "002884"
  - "003028"
implementation:
  - frontend/src/app/pages/orders/orders-page.component.ts
  - frontend/src/app/pages/events/events-page.component.ts
  - backend/app/modules/orders/listing.py
  - backend/app/modules/events/listing.py
scope:
  - frontend/src/app/pages
  - backend/app/modules/orders
  - backend/app/modules/events
---

# The chip Status of a list shows the statuses of its status list

The chip `Status` of the page `Bestellungen` and of the page `Veranstaltungen` must offer only the statuses of the status list of its element (spec 003035). It must show their names in the order of the list. A person must be able to pick several statuses. A page that opens without a status in the address must pick all statuses of the kind `open` (spec 003036). The list must show each element in a picked status. The code must read the statuses from the list and must not name a status key or a fixed segment. The chip must not show a count.

Reason: The name of the chip is `Status`, so it must show the statuses of the rows with the same names. A segment with its own name and its own rule, for example a segment "Geliefert" that holds only a part of the status "Geliefert", says something different from the row. The work that goes on is what a person needs first, so the statuses of the kind `open` are the start.

Test: A backend unit test lists the Bestellungen of two picked statuses and leaves out a third. A frontend unit test opens each page without a status in the address and reads the statuses of the kind `open` picked in the chip.
