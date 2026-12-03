---
id: "003285"
title: The meeting settings hold the rules of the statute
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
tests:
  - "backend/tests/integration/modules/livevote/test_meeting_periods.py:test_periods_start_values_update_bounds_and_audit"
  - "backend/tests/integration/modules/livevote/test_meeting_periods.py:test_the_attendance_counts_the_kinds_of_the_settings"
  - "backend/tests/integration/modules/livevote/test_plan_agenda_vote.py:test_the_item_of_a_plan_takes_the_rule_of_the_settings"
  - "backend/tests/integration/modules/voting/test_circular_vote.py:test_a_circular_vote_takes_the_rule_of_the_settings"
  - "backend/tests/integration/modules/livevote/test_public_meeting.py:test_guests_of_a_gremium_with_a_quorum_vote_while_the_setting_is_off"
  - "backend/tests/unit/modules/livevote/test_meeting_periods_unit.py:test_the_rules_of_the_statute_are_checked"
  - "frontend/src/app/pages/admin/deadlines/meeting-periods/meeting-periods.component.spec.ts:MeetingPeriodsSettingsComponent"
implementation:
  - backend/app/modules/meetings/models.py
  - backend/app/modules/meetings/periods.py
  - backend/migrations/versions/b3f7c2e91a4d_statute_rules.py
  - backend/app/modules/admin/schemas.py
  - backend/app/modules/livevote/vote_build.py
  - backend/app/modules/voting/circular.py
  - backend/app/modules/livevote/service/service_base.py
  - backend/app/modules/livevote/service/lifecycle.py
  - backend/app/modules/meetings/absence.py
  - backend/app/modules/gremien_overview/attendance_export.py
  - frontend/src/app/pages/admin/deadlines/meeting-periods/meeting-periods.component.ts
scope:
  - backend/app/modules/meetings
  - backend/app/modules/admin
  - backend/app/modules/livevote
  - backend/app/modules/voting
  - backend/app/modules/gremien_overview
  - frontend/src/app/pages/admin
---

# The meeting settings hold the rules of the statute

The meeting settings (spec 000917) must also hold these values with these start values:

| Value | Start value | Effect |
| --- | --- | --- |
| `planVoteRule` | `members_majority` | the rule of a vote on a Haushaltsplan or a Nachtrag (spec 000899) |
| `circularVoteRule` | `members_majority` | the rule of an Umlaufverfahren (spec 000914) |
| `guestsWatchWithQuorum` | on | guests of a meeting of a Gremium with a quorum only watch (spec 000905) |
| `attendanceKinds` | `ordinary` | the meeting kinds that the attendance counts and exports (spec 000920), (spec 000923) |

A rule value must be one of the majorities of the votes. `attendanceKinds` must hold at least one meeting kind. The admin page "Sitzungen" must edit the values with the permission `admin.deadlines`. A change must write an audit entry.

Reason: These rules come from one statute. The start values keep the behaviour of today, and another student body sets its own rules without a release.

Test: An integration test of the settings route saves each value and reads it back, and a vote on a plan takes the stored rule.
