---
id: "000420"
title: The lead can enter a pool substitute
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/delegations/pool_seat.py
  - frontend/src/app/features/meetings/lead-substitute-dialog/lead-substitute-dialog.component.ts
scope:
  - backend/app/modules/delegations
  - backend/app/modules/livevote
---

# The lead can enter a pool substitute

During a live meeting, the lead must be able to enter a pool substitute (spec 003524) for an absent voting member (spec 003543).

Reason: The lead sees who is in the room. A substitute without a device can still take the seat.

Test: An integration test enters a pool substitute for an absent voting member as the lead and finds the seat.
