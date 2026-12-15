---
id: "003527"
title: The page Teams lists the teams and each team has one page
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003072"
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The page Teams lists the teams and each team has one page

The navigation must have one entry "Teams" (EN "Teams") that opens `/teams`. The page must list the teams that the person may read (spec 003574), with a child below its parent. Each row must show the name of the team, its number of members (spec 003543) and "Läuft" while a meeting of the team is live. Each team must have one page with one tab for each of its features that are on, the tab "Mitglieder" (spec 003572) and the tab "Sub-Teams". The platform must not have a second page for a Gremium. The old route `/committees` must lead to `/teams`.

Reason: One list and one page replace the tab Teams with the Gremien and their own teams, and the Gremium pages.

Test: A UI test opens a team with `meetings` on and finds the tab Sitzungen, and a team without it and finds no such tab. The list shows a child below its parent. `/committees` lands on `/teams`.
