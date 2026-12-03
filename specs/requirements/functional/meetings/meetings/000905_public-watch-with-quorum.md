---
id: "000905"
title: A Gremium with a quorum can let guests only watch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
replaces:
  - "000104"
tests:
  - "backend/tests/integration/modules/livevote/test_public_meeting.py:test_a_gremium_with_a_quorum_lets_guests_only_watch"
  - "backend/tests/unit/modules/livevote/test_public_meeting_lead_unit.py:test_a_stale_vote_mode_becomes_watch_at_the_switch_on"
implementation:
  - backend/app/modules/livevote/service/lifecycle.py
  - backend/app/modules/livevote/service/service_base.py
  - frontend/src/app/features/meetings/public-join/public-join-settings.component.html
scope:
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
---

# A Gremium with a quorum can let guests only watch

While the setting `guestsWatchWithQuorum` (spec 003285) is on, a meeting of a Gremium with a quorum must allow public participation by QR code only in the mode "nur zuschauen", and the server must refuse the mode "Gäste dürfen abstimmen" for such a meeting. Every other meeting must follow `guestsMayVote` (spec 000904).

Reason: A guest ballot cannot count for a quorum. Whether guests of such a meeting may vote at all is a rule of the statute, so it is a setting.

Test: An integration test that switches public participation on for a Gremium with a quorum.
