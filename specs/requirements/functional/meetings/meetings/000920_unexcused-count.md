---
id: "000920"
title: The team page counts the unexcused absences of a term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/meetings/absence.py
  - backend/app/modules/team_pages/service.py
  - frontend/src/app/features/teams/team-attendance/team-attendance.component.ts
scope:
  - backend/app/modules/team_pages
  - frontend/src/app/features/teams
---

# The team page counts the unexcused absences of a term

The attendance view of a team must show for each member the number of closed meetings of the kinds of the setting `attendanceKinds` (spec 003285) of the current term with the status `absent`. A term must start on the first day of the `termStartMonth` of the team (spec 000948).

Reason: A member loses the Mandat after a fixed number of unexcused absences in one Amtszeit.

Test: An integration test of the attendance route over two terms.
