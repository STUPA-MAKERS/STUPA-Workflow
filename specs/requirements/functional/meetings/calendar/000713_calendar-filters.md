---
id: "000713"
title: The Kalender filters by kind and by team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/calendar/calendar.util.ts
scope:
  - frontend/src/app/features
---

# The Kalender filters by kind and by team

The Kalender must have a filter for the kind of entry and a filter for the team, in the filter controls that the lists of the app use. The team filter must keep the entries without a team only when no team is picked.

Reason: A member of several teams needs the dates of one team alone.

Test: A frontend unit test picks a team and checks that a private Termin is not shown.
