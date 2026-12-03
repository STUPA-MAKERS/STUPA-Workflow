---
id: "003274"
title: The phone bottom bar shows four fixed entries
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - frontend/src/app/layout/nav.service.ts
scope:
  - frontend/src/app/layout
---

# The phone bottom bar shows four fixed entries

The phone bottom bar (spec github.com/STUPA-MAKERS/ui-kit:000195) must show "Aktivität", "Anträge", "Sitzungen" and "Aufgaben", then "Mehr". An entry that the person may not open is left out.

Reason: These are the pages that a member opens most on a phone. The bar stays the same, so the thumb finds each entry at its place.

Test: A unit test of the navigation reads the bar keys `activity`, `applications`, `meetings` and `tasks`.
