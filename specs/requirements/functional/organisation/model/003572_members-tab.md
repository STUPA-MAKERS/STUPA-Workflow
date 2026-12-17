---
id: "003572"
title: The tab Mitglieder lists the members by role and the substitutes apart
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/features/teams
  - backend/app/modules/teams
---

# The tab Mitglieder lists the members by role and the substitutes apart

The tab "Mitglieder" of a team must list the current members of the team by role. A person who holds `team.vote.substitute` and no `team.vote.cast` in the team must show in a separate group "Stellvertretung" (EN "Substitutes"), not among the other members. The tab must show the history of the memberships only to a person with `team.role.manage` in the team, `org.admin.role.manage` or `org.admin.office.assign`. A person who can assign a role (spec 003506) must be able to add, change and remove its memberships in this tab. The tab of the root team must not list the holders of the role `member` (spec 003540).

Reason: The members see who has a seat and who stands in. Who held a role in the past is personal data, so only the persons who manage the roles read it.

Test: A UI test opens the tab as a member and finds the voting members by role, the substitute in the group "Stellvertretung" and no history. A person with `team.role.manage` finds the history and the add action.
