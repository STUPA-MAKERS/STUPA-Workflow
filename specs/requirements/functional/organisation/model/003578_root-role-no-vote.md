---
id: "003578"
title: A role of the root team holds neither vote.cast nor delegation.substitute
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

# A role of the root team holds neither vote.cast nor delegation.substitute

A role of the root team must not hold `vote.cast` or `delegation.substitute`. A request that gives one of the two to a role of the root team must get 422 `permission_not_for_root_role`.

Reason: A permission of the scope `team` in a role of the root team acts in each team (spec 003538). A vote and a seat of a substitute belong to the members of one team, so no role must give them in all teams at once.

Test: An integration test gives `vote.cast` to a role of the root team and gets 422. The same request with `delegation.substitute` gets 422. The same request with `session.manage` gets 200.
