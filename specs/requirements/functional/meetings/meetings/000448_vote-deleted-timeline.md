---
id: "000448"
title: The timeline shows a deleted vote
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation:
  - backend/app/modules/livevote/service/lifecycle.py
  - backend/app/modules/applications/service/reads.py
  - frontend/src/app/features/apply/status-timeline.component.ts
scope:
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
  - backend/app/modules/applications
---

# The timeline shows a deleted vote

When the delete of a vote or of its meeting removes a vote, the timeline of the decided Antrag must show "Abstimmung gelöscht" at the decision of the vote.

Reason: The vote can now go alone (spec 003140), so the text must not name the meeting.
