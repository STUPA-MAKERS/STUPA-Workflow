---
id: "000059"
title: Permissions are checked on the server
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/deps.py
  - backend/app/modules/auth/policy.py
scope:
  - backend/app/
---

# Permissions are checked on the server

The backend must check every permission. Roles and owner come from the session, never from the request body. A permission of the scope `organisation` (spec 003537) is a route gate (`require_principal("perm")`). A permission of the scope `team` goes into `app/modules/auth/policy.py`, which asks the holder query (spec 003706). An object rule is a bare gate plus an entry in `OBJECT_CHECK_ROUTES`.

Reason: A client can send each value. Only a check on the server protects the data.

Test: `backend/tests/unit/test_route_gates.py`
