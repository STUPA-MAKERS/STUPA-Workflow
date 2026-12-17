---
id: "003535"
title: A switch-off of meetings needs a team without running use
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A switch-off of meetings needs a team without running use

A switch-off of `meetings` must get 409 `team_feature_in_use` while one of these is true:

- A meeting of the team is live.
- A vote of the team is open.
- An Antragsart names the team.

The answer must list what blocks the switch.

Reason: A live meeting or an open vote must end in an ordered way. An Antragsart without its team sends its Anträge to no meeting.

Test: An integration test switches `meetings` off with a live meeting, with an open vote and with an Antragsart of the team, and gets 409 each time. After the end of all three, the switch gets 200.
