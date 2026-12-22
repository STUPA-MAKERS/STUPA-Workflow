---
id: "003915"
title: "The page Link-Hosts has no heading above its list"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "frontend/src/app/pages/admin/link-hosts/link-hosts.component.spec.ts:LinkHostsComponent (spec 003394)"
implementation:
  - frontend/src/app/pages/admin/link-hosts/link-hosts.component.ts
scope:
  - frontend/src/app/
---

# The page Link-Hosts has no heading above its list

The page "Link-Hosts" (spec 003394) must show its list of hosts without the heading "Hosts". The field to add a host must stay below the list. The pages "Hilfe", "Funktionen", "Bestellzustände" and "Veranstaltungszustände" must also have no heading above a group.

Reason: A small page has one subject, so a heading inside the page only repeats the title of the page.

Test: A frontend unit test opens `/admin/link-hosts` and finds no heading of level 2.
