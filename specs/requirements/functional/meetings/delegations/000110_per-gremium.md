---
id: "000110"
title: Vote delegation is a team setting
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/app/modules/team_pages/meeting_settings.py
  - backend/app/modules/delegations/service.py
scope:
  - backend/app/modules/delegations
  - frontend/src/app/features/meetings
  - backend/app/modules/teams
---

# Vote delegation is a team setting

Vote delegation must be on or off only per team (`allowVoteDelegation`). It must not be a setting of the instance, a person or a role.
