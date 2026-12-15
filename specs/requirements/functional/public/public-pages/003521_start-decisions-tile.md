---
id: "003521"
title: The start page has a tile "Beschlüsse"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - frontend/src/app/pages/home.component.ts
scope:
  - frontend/src/app/pages
---

# The start page has a tile "Beschlüsse"

The start page must show a tile "Beschlüsse" directly after the tile "Protokolle". The tile must open `/decisions`. The tile must show only when the tile "Protokolle" shows. The tile "Protokolle" must name only the protocols.

Reason: The decisions page has no other way in from the public pages (spec 002402).

Test: A frontend unit test of the start page finds the tile with the link `/decisions` after the tile "Protokolle" while a public protocol exists, and does not find it without a public protocol.
