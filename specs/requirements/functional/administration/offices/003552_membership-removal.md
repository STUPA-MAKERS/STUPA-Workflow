---
id: "003552"
title: The removal of a running membership sets its end to yesterday
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
---

# The removal of a running membership sets its end to yesterday

The removal of a membership that started before today and is valid today must set its end date to yesterday. The removal of a membership that starts today or later must delete it. The removal of a membership that ended before today must get 409 `membership_ended`.

Reason: A removal must not change the past. A membership that never gave a right is no history.

Test: An integration test removes a running membership and finds it in the history with the end date yesterday. It removes a membership that starts tomorrow and finds no row. The removal of an ended membership gets 409 and does not change its end date.
