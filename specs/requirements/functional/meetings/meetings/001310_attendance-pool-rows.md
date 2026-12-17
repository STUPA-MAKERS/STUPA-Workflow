---
id: "001310"
title: The attendance matrix shows the substitutes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/unit/modules/team_pages/test_tabs_service.py:test_attendance_pool_rows"
  - "backend/tests/integration/modules/team_pages/test_team_tabs.py:test_attendance_matrix"
implementation:
  - backend/app/modules/team_pages/service.py
  - frontend/src/app/features/teams/team-attendance/team-attendance.component.ts
scope:
  - backend/app/modules/team_pages
  - frontend/src/app/features/teams/team-attendance
---

# The attendance matrix shows the substitutes

The attendance matrix of a team (tab "Anwesenheit") must have a pool row for each substitute of the team (spec 003524) and for each person who took a pool seat (spec 000113) in the range. A pool row must show also a substitute without a seat in the range. A substitute who is no voting member (spec 003543) must have no member row, unless the range holds a present, excused or transferred meeting of that person as a voting member. A voting member who is also a substitute must have a member row and a pool row.

Reason: The team must see who represents its voting members, and how often.

Test: A backend unit test and an integration test read the matrix of a team with a substitute who is no voting member, a voting member who is also a substitute and a substitute without a seat.
