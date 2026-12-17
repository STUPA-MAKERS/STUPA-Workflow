---
id: "000113"
title: A pool substitute takes a free seat
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "000447"
implementation:
  - backend/app/modules/delegations/pool_seat.py
  - backend/app/modules/voting/service
scope:
  - backend/app/modules/delegations
  - frontend/src/app/features/meetings
  - backend/app/modules/voting
  - frontend/src/app/features/voting
---

# A pool substitute takes a free seat

A pool substitute (spec 003524) must be able to vote for a voting member (spec 003543) who is not checked in, without an announcement and without a delegation. The substitute must represent this voting member (spec 003563). The pool seat must need only a live meeting. The substitute needs no `team.vote.cast`.

Reason: A substitute stands in when a voting member does not come. An announcement before the meeting is often not possible.

Test: An integration test takes a pool seat for an absent voting member in a live meeting and casts a ballot. A seat for a voting member whom the substitute does not represent gets 403.
