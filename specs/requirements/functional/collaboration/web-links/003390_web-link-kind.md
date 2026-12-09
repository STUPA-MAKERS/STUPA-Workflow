---
id: "003390"
title: A web address is a kind of link end
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/web_links/links.py
  - backend/app/modules/web_links/models.py
  - backend/app/modules/todos/models.py
  - backend/app/modules/todos/link_service.py
  - frontend/src/app/features/todos/todos.util.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# A web address is a kind of link end

A link (spec 001400) must be able to connect an element of the platform with a web address. The kind must be `url`, with the name `Web-Link` (`Web link`), and it must be the last kind in the order of (spec 001400). Two `url` ends must not link to each other.

The platform must store each address once, in the table `linked_url`, with the normalised address of (spec 003391), its host and an optional title of at most 200 characters. The id of the row must come from the normalised address, so the same address gives the same row. The link must point to that row (spec 001402). When the last link of a row goes, the row must go too.

The title belongs to the address and shows on each element that links it. A person can type a title when the person adds a link. A new title that is not empty must replace the stored title. An empty title must keep the stored title. Without a title, the end must show the address without `https://`.

Reason: A page on the web belongs to an Antrag, a TOP or a card, for example the page of a supplier or a document in a shared folder. One row for each address keeps one title for all elements that link it.

Test: A backend unit test links an Antrag and a card to the same address and gets one row, refuses a link between two addresses, replaces the title with a new title and keeps it with an empty title, and deletes the row with its last link.
