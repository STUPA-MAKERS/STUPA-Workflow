---
id: "002400"
title: The public protocols have one page per team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
  - backend/app/modules/protocol/public.py
scope:
  - frontend/src/app/features/public-protocols
  - frontend/src/app/app.routes.ts
---

# The public protocols have one page per team

The page `/protocols` must list the public teams that have at least one public protocol (spec 000171), by name. A row must show the day of the newest public protocol of its team and must show no count. A row must open the page `/protocols/<slug>` of its team. The page of a team must list the public protocols of that team only, with the search and the Semester filter. It must not have a team filter. The page of one protocol must stay at `/protocols/<id>`.

Reason: Each team keeps its own protocols. A reader looks for the protocols of one team, so a page per team is shorter than one list with a filter.

Test: A frontend unit test opens `/protocols` and finds one row per public team, and opens `/protocols/<slug>` and finds that the list reads only the protocols of that team.
