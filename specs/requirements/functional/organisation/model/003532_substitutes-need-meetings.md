---
id: "003532"
title: The feature substitutes needs the feature meetings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The feature substitutes needs the feature meetings

A switch-on of `substitutes` in a team without `meetings` must get 422 `feature_needs_meetings`. A switch-off of `meetings` must switch off `substitutes` in the same request.

Reason: A substitute takes a seat in a meeting. Without meetings, the pool has no use.

Test: An integration test switches `substitutes` on without `meetings` and gets 422. It switches `meetings` off in a team with both and reads both as off.
