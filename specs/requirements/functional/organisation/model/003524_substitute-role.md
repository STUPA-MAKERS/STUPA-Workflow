---
id: "003524"
title: A substitute holds a role with delegation.substitute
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

# A substitute holds a role with delegation.substitute

A person must be a substitute of a team when the person holds a role of the team with the permission `delegation.substitute`. A membership of such a role can name a list of members of the team whom the substitute represents. With an empty list, the substitute represents each member. The rules of the substitute pool (the free seat, the seat limit, the live meeting, the election) must stay as they are and must read the substitutes from the holder query. The platform must not have a separate list of substitutes.

Reason: The substitute pool is a list of persons with one behaviour, so it is a role. It then comes from the IdP or from the platform, with a term, like each role.

Test: An integration test gives a person a role with `delegation.substitute` for two members and finds the person as a pool substitute of only these two members.
