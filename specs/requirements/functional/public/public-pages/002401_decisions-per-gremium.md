---
id: "002401"
title: The public decisions have one page per team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
scope:
  - frontend/src/app/features/public-protocols
  - frontend/src/app/app.routes.ts
---

# The public decisions have one page per team

The page `/decisions` must list the same teams as `/protocols` (spec 002400). A row must open the page `/decisions/<slug>` of its team. The page of a team must list the public decisions (spec 000926) of that team only, with the search and the Semester filter. It must not have a team filter.

Reason: The decisions belong to the team that made them, as its protocols do.

Test: A frontend unit test opens `/decisions/<slug>` and finds that the list reads only the decisions of that team.
