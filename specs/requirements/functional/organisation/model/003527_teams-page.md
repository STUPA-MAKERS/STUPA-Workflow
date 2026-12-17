---
id: "003527"
title: The page Teams lists the teams and each team has one page
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "003072"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The page Teams lists the teams and each team has one page

The navigation must have one entry "Teams" (EN "Teams") that opens `/teams`. The page must list the teams that the person may read (spec 003574), with a child below its parent. Each row must show the name of the team, its number of members (spec 003543) and "Läuft" while a meeting of the team is live. Each team must have one page with one tab for each of its features that are on, the tab "Mitglieder" (spec 003572) and the tab "Sub-Teams". The page Teams and the page of a team must only show a team: they must have no action that makes, renames, archives or deletes a team or a child team, also not in the tab "Sub-Teams". These actions are only in the Verwaltung (spec 003598, 003599). Besides this page, only the page Teams of the Verwaltung must show the settings of a team (spec 003597). The old routes `/committees` and `/committees/<id>` must lead to `/teams` and `/teams/<id>` (spec 000592).

Reason: One list and one page for each team replace the lists and the pages of the old model.

Test: A UI test opens a team with `meetings` on and finds the tab Sitzungen, and a team without it and finds no such tab. The list shows a child below its parent. `/committees` lands on `/teams`. A person with `org.admin.team.manage` finds no action "Neues Team", "Umbenennen", "Archivieren" or "Team löschen" on `/teams`, on the page of a team and in its tab "Sub-Teams".
