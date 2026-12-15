---
id: "003518"
title: A person holds a role through a membership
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

# A person holds a role through a membership

A person must hold a role only through a membership. A membership must have the person, the role, a start date, an optional end date and a source: `oidc`, `manual` or `bootstrap`. The source of a membership must be the source of its role (spec 003504), except `bootstrap`. A membership must give the role only in its term (spec 003507). A person can hold several roles in one team. The permissions of all valid roles of a person must add up. A count of persons, for example the quorum, must count a person once, whatever the number of the roles.

Reason: Today four tables say that a person holds something: role assignments, group mappings, Gremium memberships and team members. One membership with a term and a source replaces them and gives each role a history.

Test: An integration test gives a person two roles in one team and finds the permissions of both. The quorum of a meeting counts the person once.
