---
id: "003526"
title: admin.teams manages the teams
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

# admin.teams manages the teams

A person with `admin.teams` must be able to make and change each team, to set its parent, to switch each of its features, to change its meeting settings, and to archive and delete it within the limits of spec 003566 and 003567.

Reason: One permission manages each team, as one permission managed each Gremium (spec 003562).

Test: An integration test makes a team, sets its parent, switches `meetings` on and changes a meeting setting with `admin.teams` and gets 200 each time. A person without it gets 403.
