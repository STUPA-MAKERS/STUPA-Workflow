---
id: "000941"
title: The absence count and the export offer each term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/unit/modules/team_pages/test_teams_service.py:test_attendance_of_a_past_term_counts_this_term_only"
  - "backend/tests/unit/modules/team_pages/test_teams_router.py:test_attendance_passes_the_term"
  - "frontend/src/app/features/teams/team-attendance/team-attendance.component.spec.ts:term"
implementation:
  - backend/app/modules/team_pages/service.py
  - frontend/src/app/features/teams
scope:
  - backend/app/modules/team_pages
  - backend/app/modules/meetings
  - frontend/src/app/features/teams
---

# The absence count and the export offer each term

The count of the unexcused absences of a team (spec 000920) and the attendance export must offer each term in which the team had a meeting. The current term must be the choice at the start.

Reason: A question about the absences of a member often comes after the end of the Amtszeit.

Test: A backend unit test reads the count of a past term and finds the absences of this term only.
