---
id: "001015"
title: An empty Info tab shows only to its editors
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - frontend/src/app/features/teams/teams.util.ts
  - frontend/src/app/features/teams/team-info
scope:
  - frontend/src/app/features/teams
---

# An empty Info tab shows only to its editors

When a team has no text and no link, the Info tab must show only to a holder of `team.info.edit`. The editor must then see the empty state of the app (spec github.com/STUPA-MAKERS/ui-kit:000205) with the action "Info bearbeiten". A reader must not see an empty Info tab, and the first other tab must open.

Reason: An empty tab tells a reader nothing and costs a tap.

Test: A component test with and without `team.info.edit`.
