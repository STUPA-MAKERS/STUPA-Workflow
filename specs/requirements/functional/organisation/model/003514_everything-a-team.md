---
id: "003514"
title: Each group of persons is a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
replaces:
  - "003060"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Each group of persons is a team

Each group of persons in the platform must be a team: the organisation, a Gremium, a committee, a working group. A team must have a name, a default language and an optional parent team (spec 003530). A team must have no slug: only its id (a UUID) identifies it. The table `team` must have no column `slug`, no request and no answer of the API must have a field `slug` of a team, and the search must not match a slug. Each address of a team must name the team by its id. A new team must start with the default language of the site. A team must have no kind. The behaviour of a team must come only from its features (spec 003515) and from the permissions of its roles (spec 003520).

Reason: A Gremium and a team were two concepts for one thing, and a Gremium also had an own team. One concept makes the model, the pages and the rights simpler.

Test: An integration test makes a team, switches `meetings` on and finds the meeting routes of the team. A review finds no column and no code path for a kind of team. A backend unit test finds no column `slug` in the table `team` and no field `slug` in a team schema of the OpenAPI document.
