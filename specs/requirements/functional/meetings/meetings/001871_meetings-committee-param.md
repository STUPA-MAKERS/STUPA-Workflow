---
id: "001871"
title: The meeting list reads the team filter from the URL
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "frontend/src/app/features/meetings/meetings.component.spec.ts:MeetingsComponent"
  - "frontend/src/app/features/meetings/meetings-list/meetings-list.component.spec.ts:MeetingsListComponent"
  - "frontend/src/app/features/teams/team-detail/team-detail.component.spec.ts:TeamDetailComponent"
implementation:
  - frontend/src/app/features/meetings/meetings.component.ts
  - frontend/src/app/features/meetings/meetings-list/meetings-list.component.ts
  - frontend/src/app/features/meetings/meetings-timeline.service.ts
  - frontend/src/app/features/teams/team-meetings/team-meetings.component.html
  - frontend/src/app/features/teams/team-detail/team-detail.component.ts
scope:
  - frontend/src/app/features/meetings
  - frontend/src/app/features/teams
---

# The meeting list reads the team filter from the URL

`/meetings?team=<id>` must open the meeting list with the team chip set to that team. A pick in the team chip must write `team` into the URL, and "Alle Teams" must remove it. An id that the chip does not offer must drop, and the list must show every meeting. "In „Sitzungen“ öffnen" on the tab "Sitzungen" of a team and the same item in the ⋮ menu of the team must open `/meetings?team=<id>`. The chips "Zeitraum" and "Protokoll" of the tab must not go into the link, because the meeting list has no such filter. The page must read the old query key `committee` like `team` (spec 000592).

Reason: The link opened every meeting of every team, so the person had to pick the team again in the chip.

Test: the meeting specs open the list with `?team=` and check the request, the URL after a pick and the drop of an unknown id. The team specs check the link.
