---
id: "003514"
title: Each group of persons is a team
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

# Each group of persons is a team

Each group of persons in the platform must be a team: the organisation, a Gremium, a committee, a working group. A team must have no kind. Exactly one team must be the root team: it stands for the organisation and has no parent. The migration must give the root team the name of the site from the branding and the slug `organisation`; a person with `admin.teams` can change its name. Each other team can have one parent team. The parent must only order the list of teams; a member or a role of a parent must give nothing in a child, and a member or a role of a child must give nothing in the parent. A team must not be its own ancestor (422).

Reason: Today a Gremium and a team are two concepts for one thing, and a Gremium also has an own team. One concept makes the model, the pages and the rights simpler. The behaviour of a team comes from its features (spec 003515) and the permissions of its roles (spec 003520), not from a kind.

Test: An integration test makes a team with a parent and finds no permission of the parent in the child. A second root team gets 409. A cycle of parents gets 422.
