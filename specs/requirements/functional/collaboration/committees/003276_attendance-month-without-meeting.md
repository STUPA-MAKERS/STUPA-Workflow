---
id: "003276"
title: A month without a meeting is a narrow column with a dash
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/teams/team-attendance
scope:
  - frontend/src/app/features/teams
---

# A month without a meeting is a narrow column with a dash

In the attendance matrix of a team, a month without a closed meeting must be a narrow column. Its head must show only the month. Each of its cells must show a dash without a box, also for a person who was not a member in that month.

Reason: A range often holds months without a meeting, for example the lecture-free time. Boxes in these months fill most of the matrix and hide the months that hold data.

Test: `frontend/src/app/features/teams/team-attendance/team-attendance.component.spec.ts`.
