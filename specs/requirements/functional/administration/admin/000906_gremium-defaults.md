---
id: "000906"
title: A team starts its meetings with the meeting defaults
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/livevote/test_open_window.py:test_gremium_defaults_leave_an_old_gremium"
  - "backend/tests/unit/modules/livevote/test_open_window.py:test_update_gremium_defaults_audits_only_the_change"
implementation:
  - backend/app/modules/livevote/open_window.py
  - backend/app/modules/admin/router/settings_router.py
  - backend/app/modules/meetings/models.py
  - frontend/src/app/pages/admin/committees/gremium-defaults-dialog/gremium-defaults-dialog.component.ts
  - frontend/src/app/pages/admin/committees/gremium-dialog/gremium-dialog.component.ts
scope:
  - backend/app/modules/admin
  - backend/app/modules/meetings
  - backend/app/modules/gremien
  - frontend/src/app/pages/admin
---

# A team starts its meetings with the meeting defaults

The meeting settings must hold the defaults `quorumPercent` 40, `repeatQuorumPercent` 25, `guestsMayVote` off, `allowVoteDelegation` off, `delegationLeadMinutes` 120, `delegationMaxPerDelegate` 2 and `termStartMonth` 10 (spec 000948). A team whose feature `meetings` is switched on for the first time must start with these values. A change of a default must not change a team that has meeting settings.

Reason: The start values are common values. Each student body sets the values of its own statute, and an admin must be able to follow a change of the statute without a release.

Test: An integration test that changes a default and reads a team that had meeting settings before.
