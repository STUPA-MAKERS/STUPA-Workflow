---
id: "003083"
title: An Event links one pretix event or one date of a series
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/event_sales/links.py
  - backend/app/modules/event_sales/router.py
  - backend/app/modules/pretix/client.py
  - frontend/src/app/pages/events/event-form.component.ts
  - frontend/src/app/pages/events/event-pretix-link.ts
scope:
  - backend/app/
  - frontend/src/app/
---
# An Event links one pretix event or one date of a series

The form of an Event must have the field `Pretix-Veranstaltung`: a picker that lists the events of the organizer of the connection by name and date. When the chosen pretix event is a series, the form must also show the field `Pretix-Termin`. It must list the entry `Ganze Reihe` and each date of the series by name and day, the newest first. An empty field `Pretix-Termin` must link the whole series. The link must keep the organizer of the connection. While the connection names a different organizer, the platform must not read, show or book the link. An Event must link at most one pretix event or one date. A pretix event or a date must belong to at most one Event. A series must belong either as a whole to one Event or date by date to Events, never both. Else the API must answer 409 `pretix_event_taken`. A person must set or remove the link only when the person writes the Event through its team (spec 003026) and holds `org.integration.pretix.use` (spec 003091). When the Event has no shop (spec 003024), the link must set the shop to the public address of the pretix event. For a date, the shop must be that address with the id of the date and `/` added.

Reason: The platform reads the sales of the shop that belongs to the Event. A person chooses the shop, because the names in pretix and in the platform often differ. One date of a series is often one Event of its own. A series that is linked as a whole and also date by date would count and book each order twice.

Test: A backend unit test links a pretix event, reads the shop address, gets 409 for a second Event with the same pretix event, and reads no sales of the link after a change of the organizer. It links two dates of a series to two Events, reads the shop address of a date, and gets 409 for a link of the whole series and for a second Event with the same date.
