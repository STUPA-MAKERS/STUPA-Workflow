---
id: "003536"
title: The data of a feature that is off shows in no place
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The data of a feature that is off shows in no place

While a feature of a team is off, no public page must show the data of the feature. The search, the graph and the links must show no element of the feature. This applies to each person, also to a person with `org.admin.team.manage`.

Reason: A search hit on an element whose page answers 404 (spec 003534) helps nobody. An exception for admins makes such hits.

Test: An integration test switches `meetings` off. The public protocols page does not show the protocols of the team. The search of a person with `org.admin.team.manage` finds no meeting of the team.
