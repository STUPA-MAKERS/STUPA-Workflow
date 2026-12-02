---
id: "003261"
title: Nextcloud ends stay out of documents and messages
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-02
implementation: null
scope:
  - backend/app/
---

# Nextcloud ends stay out of documents and messages

A Nextcloud end must not appear in a PDF, a public page, a mail, a webhook or the global search. The graph page must show a Nextcloud end only to a reader who can see the file by (spec 003257), with its edges, and must have a filter for the kind.

Reason: These outputs go to readers whose access the platform cannot ask Nextcloud for (spec 000177).

Test: A backend unit test renders the protocol of a TOP with a Nextcloud link and finds no Nextcloud value, and reads the graph as a reader with and without access.
