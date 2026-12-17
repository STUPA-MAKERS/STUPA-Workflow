---
id: "000367"
title: Roster names are visible only to the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/delegations/service.py
scope:
  - backend/app/modules/delegations
---

# Roster names are visible only to the team

Only a person with `team.meeting.view` in the team of the meeting (spec 003576) or with `org.admin.office.assign` (spec 003579) must see the roster and pool names.

Reason: The names of the persons who are absent and of the substitutes are for the team. A member, a substitute and the meeting lead hold `team.meeting.view` (spec 003577).

Test: An integration test reads the roster as a member and as a person with `org.admin.office.assign`. A person without `team.meeting.view` in the team gets no names.
