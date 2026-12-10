---
id: "003396"
title: A web link shows to each reader of the other element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/todos/link_rights.py
  - backend/app/modules/todos/links.py
scope:
  - backend/app/modules/todos
---

# A web link shows to each reader of the other element

A web address has no readers of its own. Each person who reads the other element of a link must see the `url` end with its address and its title. The end must never show as `kein Zugriff` (spec 001405). A person must be able to add or remove a link with a `url` end with the change right of the other element (spec 001404). The integration must not have a permission of its own.

Reason: The page on the web has its own access rules. The address and its title are a part of the element that links it.

Test: A backend unit test reads a link from an Antrag to an address as a reader of the Antrag, and adds a link as a person with the edit right of the Antrag and as a person without it.
