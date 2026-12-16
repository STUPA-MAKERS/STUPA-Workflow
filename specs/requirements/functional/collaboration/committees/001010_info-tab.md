---
id: "001010"
title: The Info tab is the first tab of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/integration/modules/team_pages/test_team_info.py:test_empty_info_reads_for_member_and_view_all"
implementation:
  - backend/app/modules/team_pages/info.py
  - frontend/src/app/features/teams/team-info
  - frontend/src/app/features/teams/team-detail/team-detail.component.ts
scope:
  - backend/app/modules/team_pages
  - frontend/src/app/features/teams
---

# The Info tab is the first tab of a team

The page of a team with `info` on in "Teams" must have the tab "Info" (spec 003077). The tab must show a Markdown text and a list of labelled links of the team. Everyone who may read the team (spec 003574) must be able to read the tab. The tab must be the first tab and must open when the URL has no `?tab=`. The URL of the tab must be `?tab=info`.

Reason: Members need one place for the wiki, the chat groups and the standing facts of their team.

Test: A backend test of the read route for a member, a holder of `team.view` in a role of the root team and a stranger (404). A component test of the tab order.
