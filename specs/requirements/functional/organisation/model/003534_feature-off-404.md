---
id: "003534"
title: A feature that is off answers 404 to each person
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

# A feature that is off answers 404 to each person

A page, a tab and an action of a feature must be there only while the feature is on. Each API route of a feature that is off must answer 404. This applies to each person, also to a person with `admin.teams`.

Reason: One answer for all persons keeps the rule simple and gives no way around the switch. A person with `admin.teams` can switch the feature on again and then reads the data.

Test: An integration test switches `meetings` off and gets 404 on the meetings of the team, as a member and as a person with `admin.teams`. A UI test finds no tab Sitzungen on a team without `meetings`.
