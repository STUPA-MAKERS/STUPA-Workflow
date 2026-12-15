---
id: "003516"
title: A feature that is switched off keeps its data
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

# A feature that is switched off keeps its data

When a feature of a team is switched off, the platform must keep the data of the feature: meetings, votes, protocols, cards, info texts and calendar entries. The data must come back when the feature is switched on again. A public page must not show the data of a feature that is off. The search, the graph and the links must not show an element of a feature that is off, except to a person with `admin.teams`.

Reason: A protocol or a vote is evidence and must not disappear when a team changes its features.

Test: An integration test switches `meetings` off and on again and finds the same meetings. While it is off, the public protocols page does not show the protocols of the team.
