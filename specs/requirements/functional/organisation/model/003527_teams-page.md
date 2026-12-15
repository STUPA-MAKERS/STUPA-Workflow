---
id: "003527"
title: The tab Teams lists each team and has one page for each team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The tab Teams lists each team and has one page for each team

The navigation must have one entry "Teams" (EN "Teams") that lists the teams that the person may read, with a child below its parent. Each team must have one page with the tabs of its features that are on, and the tab "Mitglieder", which lists the members by role, the current ones first and then the history. The platform must not have a second page for a Gremium.

Reason: One list and one page replace the tab Teams with the Gremien and their own teams, and the Gremium pages.

Test: A UI test opens a team with `meetings` on and finds the tab Sitzungen, and a team without it and finds no such tab. The list shows a child below its parent.
