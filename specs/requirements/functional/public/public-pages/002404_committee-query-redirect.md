---
id: "002404"
title: An old team filter link opens the page of the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
scope:
  - frontend/src/app/features/public-protocols
---

# An old team filter link opens the page of the team

A link `/protocols?committee=<id>` or `/decisions?committee=<id>` with one public team must open the page of that team (spec 002400, 002401) and replace the address with `/protocols?team=<id>` or `/decisions?team=<id>`. A link with more than one team, or with no public team, must open the list of teams.

Reason: Mails, bookmarks and other pages hold links with the old filter.

Test: A frontend unit test opens `/protocols?committee=<id>` and finds the address `/protocols?team=<id>`.
