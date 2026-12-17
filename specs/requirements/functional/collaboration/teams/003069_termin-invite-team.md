---
id: "003069"
title: A Termin invites teams and persons
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "000717"
implementation: null
scope:
  - backend/app/modules/calendar
  - backend/migrations
  - frontend/src/app/features/calendar
---

# A Termin invites teams and persons

A Termin must invite any number of teams and persons. An invited team must stand for the members of the team at the time of the read. The creator must be able to invite only a team that the creator is a member of, or any team with `org.calendar.manage`.

Reason: Each team must be able to get Termine, also a team without meetings.

Test: A backend test invites a team, adds a member to the team and reads the Termin as that member.
