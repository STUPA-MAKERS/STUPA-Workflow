---
id: "003519"
title: A member of a team holds a valid role of it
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

# A member of a team holds a valid role of it

A person must be a member of a team when the person holds at least one valid role of the team on that day. The platform must not have a second list of the members of a team. Each read of the members of a team must use the holder query (spec 003522).

Reason: The members come from the roles, so a member list cannot disagree with the roles.

Test: An integration test ends the last membership of a person in a team and finds the person no more in the members of the team.
