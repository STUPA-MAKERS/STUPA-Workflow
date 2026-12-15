---
id: "002600"
title: Team verwalten opens the team on the admin page of the teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "frontend/src/app/features/gremien/gremium-detail/gremium-detail.component.spec.ts:GremiumDetailComponent"
implementation:
  - frontend/src/app/features/gremien/gremium-detail/gremium-detail.component.ts
scope:
  - frontend/src/app/features/gremien
---

# Team verwalten opens the team on the admin page of the teams

The action "Team verwalten" of the page of a team must open the page of the teams of the Verwaltung (`/admin/committees`) with the query parameter `open=<team id>`. Only a person with `admin.teams` must see the action. The button in the head and the entry in the ⋮ menu of the phone are the same action.

Reason: The meeting settings and the features of a team are on the page of the teams of the Verwaltung.

Test: A frontend test that the button and the menu entry open `/admin/committees?open=<id>`.
