---
id: "003070"
title: An external calendar belongs to a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/modules/calendar
  - backend/migrations
---

# An external calendar belongs to a team

An external calendar that is not global must belong to a team. Its entries must show to the members of the team.

Reason: The same rule as for the Termine: a team decides who sees a calendar.

Test: A backend test adds an external calendar to a team and reads its entries as a member and as a person outside the team.
