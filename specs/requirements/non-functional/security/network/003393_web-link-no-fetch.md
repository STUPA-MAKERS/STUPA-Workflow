---
id: "003393"
title: The server never calls a linked web address
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/web_links/links.py
  - frontend/src/app/features/todos/linked-list/todo-linked-list.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# The server never calls a linked web address

The platform must not send a request to a linked web address (spec 003390): no read of the title, no icon, no preview and no check that the page exists. A press on the end must open the address in a new tab with `rel="noopener noreferrer"`.

Reason: A request from the server to an address that a person chose is a path into the internal network (spec 000182). The title comes from the person, so no request is necessary.

Test: A backend unit test adds and reads a link to an address with a network mock that fails on each request. A frontend unit test finds `target="_blank"` and `rel="noopener noreferrer"` on the end.
