---
id: "000948"
title: Each team with meetings has its own start month of the term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/unit/modules/livevote/test_meeting_periods_unit.py:test_absences_count_in_the_term_of_the_team"
  - "frontend/src/app/pages/admin/teams/team-settings/team-settings.component.spec.ts:termStartMonth"
implementation:
  - backend/app/modules/teams/models.py
  - backend/app/modules/meetings/absence.py
  - backend/app/modules/team_pages/meeting_settings.py
  - backend/migrations/versions/a7d3e9b15c64_gremium_term_start_month.py
scope:
  - backend/app/modules/teams
  - backend/app/modules/meetings
  - backend/app/modules/team_pages
  - backend/app/modules/admin
  - frontend/src/app/pages/admin
---

# Each team with meetings has its own start month of the term

The meeting settings of a team must have the setting `termStartMonth` (1 to 12). A term of the team must start on the first day of this month and must run one year. The count of the unexcused absences (spec 000920) must use the value of the team. The value `termStartMonth` of the meeting defaults (spec 000906) must be only the start value of a team that gets `meetings`.

Reason: The Amtszeit is a rule of the Satzung of one team. Two teams can have different terms.

Test: A backend unit test counts the absences of two teams with different start months.
