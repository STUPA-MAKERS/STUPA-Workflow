---
id: "003398"
title: No output for other readers names a web link
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/todos/links.py
scope:
  - backend/app/
---

# No output for other readers names a web link

These outputs must not hold a value of a `url` end, and must not hold the kind `url` or a count of web links:

- each PDF of the platform;
- each answer of a route under `/api/public`;
- each mail of the platform;
- the payload of each webhook;
- the hits of `GET /api/search`;
- the iCal feed of the calendar.

A value of a `url` end is its address, its host or its title.

Reason: These outputs go to readers outside `Verknüpft`, and the same rule holds for the other external kinds (spec 003261).

Test: A backend unit test links a TOP, an Antrag and a card to an address. It renders the protocol and the Antrag PDF, reads the public protocol, builds a mail and a webhook payload of the Antrag, and searches the title of the card. No output holds the address or the title.
