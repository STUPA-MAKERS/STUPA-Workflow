---
id: "001014"
title: An Info save is versioned and audited
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/integration/modules/team_pages/test_team_info.py:test_stale_version_conflicts"
implementation:
  - backend/app/modules/team_pages/info.py
  - backend/app/modules/audit/actions.py
scope:
  - backend/app/modules/team_pages
  - backend/app/modules/audit
---

# An Info save is versioned and audited

The text and the links must save together in one request. The request must send the version that the editor read. A save against an older version must fail with 409 `team_info_version_conflict`. Each save must write one audit entry `team_info_update`.
The tab must show who changed the Info last and when.

Reason: Two managers who edit at the same time must not overwrite each other without a warning.

Test: A backend test of the 409 and of the audit entry.
