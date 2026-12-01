---
id: "003083"
title: An Event links one pretix event
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/modules/event_sales/links.py
  - backend/app/modules/event_sales/router.py
  - frontend/src/app/pages/events/event-form.component.ts
  - frontend/src/app/pages/events/event-pretix-link.ts
scope:
  - backend/app/
  - frontend/src/app/
---
# An Event links one pretix event

The form of an Event must have the field `Pretix-Veranstaltung`: a picker that lists the events of the organizer of the connection by name and date. The link must keep the organizer of the connection. While the connection names a different organizer, the platform must not read, show or book the link. An Event must link at most one pretix event, and a pretix event must belong to at most one Event, else the API must answer 409 `pretix_event_taken`. A person must set or remove the link only when the person writes the Event through its team (spec 003026) and holds `pretix.use` (spec 003091). When the Event has no shop (spec 003024), the link must set the shop to the public address of the pretix event.

Reason: The platform reads the sales of the shop that belongs to the Event. A person chooses the shop, because the names in pretix and in the platform often differ.

Test: A backend unit test links a pretix event, reads the shop address, gets 409 for a second Event with the same pretix event, and reads no sales of the link after a change of the organizer.
