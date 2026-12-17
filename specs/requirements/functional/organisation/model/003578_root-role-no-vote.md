---
id: "003578"
title: A role of the root team holds neither team.vote.cast nor team.vote.substitute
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

# A role of the root team holds neither team.vote.cast nor team.vote.substitute

A role of the root team must not hold `team.vote.cast` or `team.vote.substitute`. A request that gives one of the two to a role of the root team must get 422 `permission_not_for_root_role`.

Reason: A permission of the scope `team` in a role of the root team acts in each team (spec 003538). A vote and a seat of a substitute belong to the members of one team, so no role must give them in all teams at once.

Test: An integration test gives `team.vote.cast` to a role of the root team and gets 422. The same request with `team.vote.substitute` gets 422. The same request with `team.meeting.run` gets 200.
