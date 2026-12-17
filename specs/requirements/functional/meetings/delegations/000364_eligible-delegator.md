---
id: "000364"
title: Only a voting member delegates
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/delegations/service.py
scope:
  - backend/app/modules/delegations
---

# Only a voting member delegates

Only a voting member of the team (spec 003543) must be able to delegate. A substitute without `team.vote.cast` and a raw OIDC group must not count.

Reason: A person can give only a vote that the person has.

Test: An integration test makes a delegation as a voting member and gets 201. A substitute without `team.vote.cast` gets 403.
