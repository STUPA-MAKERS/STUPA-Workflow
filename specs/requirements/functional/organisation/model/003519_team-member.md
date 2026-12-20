---
id: "003519"
title: A member of a team holds a valid role of it
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
replaces:
  - "003061"
  - "003063"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A member of a team holds a valid role of it

A person must be a member of a team on a day when the person holds at least one valid role of the team on that day through a membership. The role `member` of the root team makes no member (spec 003540). A right that a rule gives to a member without a permission needs `team.view` from a role of the team (spec 003708). The platform must not have a second list of the members of a team. Each read of the members of a team must use the holder query (spec 003706).

Reason: The members come from the roles, so a member list cannot disagree with the roles. A substitute holds a role of the team, so a substitute is a member.

Test: An integration test ends the last membership of a person in a team and finds the person no more in the members of the team. A person with only a substitute role of the team is in its members.
