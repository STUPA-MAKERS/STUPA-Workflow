---
id: "002600"
title: Team verwalten opens the own page of the team in the Verwaltung
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "frontend/src/app/features/teams/team-detail/team-detail.component.spec.ts:TeamDetailComponent"
implementation:
  - frontend/src/app/features/teams/team-detail/team-detail.component.ts
scope:
  - frontend/src/app/features/teams
---

# Team verwalten opens the own page of the team in the Verwaltung

The action "Team verwalten" of the page of a team must open the own page of the team in the Verwaltung (spec 003598) at the address `/admin/teams/<team id>`. Only a person with `org.admin.team.manage` must see the action. The button in the head and the entry in the ⋮ menu of the phone are the same action.

Reason: Each setting of a team is on its own page in the Verwaltung (spec 003598).

Test: A frontend test that the button and the menu entry open `/admin/teams/<id>`.
