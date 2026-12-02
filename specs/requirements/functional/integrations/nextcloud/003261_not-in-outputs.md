---
id: "003261"
title: No output for other readers names a Nextcloud file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/todos/links.py
scope:
  - backend/app/
---

# No output for other readers names a Nextcloud file

These outputs must not hold a value of a Nextcloud end, and must not hold the kind `nextcloud` or a count of Nextcloud links:

- the PDF of a protocol, internal and public, and the PDF of an Antrag;
- each answer of a route under `/api/public`;
- each mail of the platform;
- the payload of each webhook;
- the hits of `GET /api/search`;
- the iCal feed of the calendar.

A value of a Nextcloud end is its `fileId`, the key of its cloud, a name, a path or an address.

Reason: The platform cannot ask Nextcloud for the access of the reader of these outputs (spec 000177).

Test: A backend unit test links a TOP, an Antrag and a card to a Nextcloud file. It renders the protocol and the Antrag PDF, reads the public protocol, builds a mail and a webhook payload of the Antrag, and searches the title of the card. No output holds the `fileId`, the key of the cloud or the word `nextcloud`.
