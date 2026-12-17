---
id: "003431"
title: The scope admin:write holds org.admin.feature.manage
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/unit/modules/auth/test_admin_scope_features.py:test_admin_write_holds_admin_features"
  - "backend/tests/unit/modules/auth/test_admin_scope_features.py:test_a_token_with_admin_write_reads_and_saves_the_switches"
  - "backend/tests/unit/modules/auth/test_admin_scope_features.py:test_a_token_without_admin_write_gets_403"
implementation:
  - backend/app/modules/auth/oauth.py
scope:
  - backend/app/modules/auth
  - mcp/
---

# The scope admin:write holds org.admin.feature.manage

The OAuth scope `admin:write` must hold the permission `org.admin.feature.manage` of (spec 000762). A token with `admin:write` of a person with `org.admin.feature.manage` must read the switches with `GET /api/admin/features` and must save them with `PUT /api/admin/features`. A token without `admin:write` must get 403 on both routes, also the token of an admin.

Reason: (spec 001200) gives the MCP the tools `get_feature_switches` and `set_feature_switches`, and (spec 001201) does not exclude the routes. Without the permission in a scope, each token gets 403 and the two tools cannot work.

Test: A backend test finds `org.admin.feature.manage` in `admin:write`, reads and saves the switches with a token with `admin:write`, and gets 403 with a token without it.
