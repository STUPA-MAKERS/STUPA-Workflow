---
id: "003442"
title: The page Veranstaltungen filters by the period
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
replaces:
  - "003028"
implementation:
  - backend/app/modules/events/listing.py
  - frontend/src/app/pages/events/events-page.component.ts
scope:
  - backend/app/modules/events
  - frontend/src/app/pages/events
---

# The page Veranstaltungen filters by the period

The page `Veranstaltungen` must have the chip `Zeitraum` after the chip `Status` (spec 003440), with the values `Kommend` and `Vergangen` and no value picked at the start. `Kommend` must hold an Event whose end, else its start, is today or later, and an Event without a start. `Vergangen` must hold an Event whose end, else its start, is before today. The list must show the Events of `Kommend` first, the earliest first, and then the Events of `Vergangen`, the newest first. The list must have the search and the chips `Team` and `Reihe`. The chip must not show a count.

Reason: The date and the status are two different things. A past Event that is not settled stays in the statuses of the kind `open` at the start of the page, so it stays visible until a person settles it.

Test: A backend unit test puts an Event of yesterday into `Vergangen`, an Event of tomorrow and one without a date into `Kommend`, and reads the order of the list without a period.
