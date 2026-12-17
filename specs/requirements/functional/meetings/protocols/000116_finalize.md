---
id: "000116"
title: Finalize needs a closed meeting and team.protocol.finalize
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/protocol/service/finalize.py
  - backend/app/modules/protocol/service/reads.py
  - frontend/src/app/features/meetings/finalize-protocol-dialog
scope:
  - backend/app/modules/protocol
  - frontend/src/app/features/meetings
  - backend/app/modules/teams
---

# Finalize needs a closed meeting and team.protocol.finalize

A protocol must be finalizable only when the meeting is closed. The person must have write access to the protocol and the team permission `team.protocol.finalize`. The header of the protocol must list all keepers.
