---
id: "002524"
title: One permission gives the use of Paperless
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_the_search_needs_the_permission_and_the_switch"
implementation:
  - backend/app/shared/permissions.py
  - backend/app/modules/paperless/router.py
scope:
  - backend/app/
  - frontend/src/app/
---

# One permission gives the use of Paperless

The permission `org.integration.paperless.use` must give the insert from Paperless (spec 002527) and the links with a Paperless end (spec 002764). No seeded role except the admin role must hold it.

Reason: Each person with the permission reads what the account of the platform reads in Paperless. An admin must give that access on purpose.

Test: A unit test searches Paperless without the permission and expects 403.
