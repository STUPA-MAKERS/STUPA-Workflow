---
id: "003516"
title: A feature that is switched off keeps its data
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A feature that is switched off keeps its data

When a feature of a team is switched off, the platform must keep the data of the feature: meetings, votes, protocols, substitutes, cards, Info texts and Termine. The data must be there again when the feature is switched on again.

Reason: A protocol or a vote is evidence and must not disappear when a team changes its features.

Test: An integration test switches `meetings` off and on again and finds the same meetings, votes and protocols.
