---
id: "000171"
title: Only final protocols of teams with public protocols are public
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/protocol/public.py
  - backend/app/modules/protocol/public_router.py
scope:
  - backend/app/modules/protocol
  - frontend/src/app/features/public-protocols
---

# Only final protocols of teams with public protocols are public

A protocol must be public only when it is final, its team has `meetings` on (spec 003536) and its team has `protocols_public`. A switch-on of `protocols_public` must publish all final protocols of the team. A protocol manager must be able to hold one protocol back.

Reason: A draft is not a record. A team decides itself whether its protocols are public.

Test: An integration test reads the public protocols without a session and finds only the final protocols of a team with `protocols_public` and `meetings` on.
