---
id: "000367"
title: Roster names are visible only to the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/delegations/service.py
scope:
  - backend/app/modules/delegations
---

# Roster names are visible only to the team

Only a person with `meeting.view` in the team of the meeting (spec 003576) or with `admin.offices` (spec 003579) must see the roster and pool names.

Reason: The names of the persons who are absent and of the substitutes are for the team. A member, a substitute and the meeting lead hold `meeting.view` (spec 003577).

Test: An integration test reads the roster as a member and as a person with `admin.offices`. A person without `meeting.view` in the team gets no names.
