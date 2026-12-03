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
  - "backend/tests/integration/modules/livevote/test_open_window.py:test_the_quorum_rule_going_on_sets_the_guests_to_watch"
  - "backend/tests/integration/modules/livevote/test_open_window.py:test_the_guest_switch_follows_the_quorum_rule"
implementation:
  - backend/app/modules/livevote/service/lifecycle.py
  - backend/app/modules/livevote/service/service_base.py
  - backend/app/modules/livevote/open_window.py
  - backend/app/modules/admin/service/gremien.py
  - frontend/src/app/features/meetings/public-join/public-join-settings.component.html
scope:
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
---

# A Gremium with a quorum can let guests only watch

While the setting `guestsWatchWithQuorum` (spec 003285) is on, a meeting of a Gremium with a quorum must allow public participation by QR code only in the mode "nur zuschauen", and the server must refuse the mode "Gäste dürfen abstimmen" for such a meeting. Every other meeting must follow `guestsMayVote` (spec 000904).

When the setting goes on, and when a Gremium gets a quorum while the setting is on, the server must set every meeting of such a Gremium that is not closed and has the mode "Gäste dürfen abstimmen" to "nur zuschauen". A change of the switch `guestsMayVote` or of the quorum must judge the guest ballots by the same rule.

Reason: A guest ballot cannot count for a quorum. Whether guests of such a meeting may vote at all is a rule of the statute, so it is a setting.

Test: An integration test that switches public participation on for a Gremium with a quorum. One that switches the setting on and finds a planned meeting of a Gremium with a quorum in the mode "nur zuschauen". One that switches `guestsMayVote` off for a Gremium with a quorum while the setting is off and finds its planned meeting in the mode "nur zuschauen".
