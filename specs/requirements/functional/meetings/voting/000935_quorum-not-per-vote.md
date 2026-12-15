---
id: "000935"
title: A vote takes its quorum from the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/unit/modules/livevote/test_livevote_cov.py:test_open_vote_refuses_a_quorum_on_one_vote_422"
implementation:
  - backend/app/modules/livevote/vote_build.py
  - backend/app/modules/livevote/schemas.py
scope:
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
  - mcp
---

# A vote takes its quorum from the team

A vote in a meeting must take its quorum in percent from the meeting settings of the team (spec 000900, 000902). The request that makes or changes a vote must not accept a quorum in percent. The dialog of a vote must not offer one.

Reason: The Satzung sets the Beschlussfähigkeit of a team. A value on one vote can set it to 0.

Test: A backend unit test sends `quorumPercent` with a new vote and gets a 422.
