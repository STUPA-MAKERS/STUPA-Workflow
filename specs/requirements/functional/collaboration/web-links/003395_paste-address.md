---
id: "003395"
title: Verknüpfen takes a pasted web address
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - frontend/src/app/features/todos/link-picker/todo-link-picker.component.ts
  - backend/app/modules/todos/links.py
scope:
  - backend/app/
  - frontend/src/app/
---

# Verknüpfen takes a pasted web address

While the list of (spec 003394) has at least one entry, the search of `Verknüpfen` (spec 001408) must have the kind `Web-Link`. A term that is an address that (spec 003391) accepts must give that address as the one hit of the kind, in the search over all kinds and with the kind `Web-Link` chosen. The hit must show the stored title of the address, if there is one. Before the link is added, the person must be able to type a title (spec 003390). A term that is an address that (spec 003391) refuses must give no hit of the kind. The search must not list other addresses.

Reason: A person has the address in the browser and pastes it. A list of the addresses that other persons linked would show links of elements that the person cannot read.

Test: A frontend unit test pastes an allowed address, types a title and adds the link. It pastes an address with a host outside the list and gets no hit. A backend unit test reads the kinds of the search with an empty list and finds no `url`.
