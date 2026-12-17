---
id: "000345"
title: Meeting rights are per team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/livevote/service/permissions.py
scope:
  - backend/app/modules/livevote
---

# Meeting rights are per team

`team.meeting.run` in the team of the meeting must manage it. The assigned protokollant and `team.protocol.edit` must be able to write status, agenda and protocol. `team.vote.run` must add the votes.
