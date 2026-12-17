---
id: "003583"
title: The permission team.manage does not exist and team.role.manage changes the roles of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The permission team.manage does not exist and team.role.manage changes the roles of a team

The permission `team.manage` must not exist. Only a person with `org.admin.team.manage` must be able to change a setting of a team: its name, its parent, its features, its language and its CD variant (spec 003526, 003530, 003565, 003569). Only a person with `org.admin.team.manage` must be able to make, archive or delete a team (spec 003565, 003566, 003567). These actions are only in the Verwaltung (spec 003598, 003599).

The permission `team.role.manage` of the scope `team` must let its holder, in the team, make, change and delete the roles of the team (spec 003546), and add, change and remove the memberships of its roles with the source `manual` (spec 003506). `team.role.manage` must give no right on the settings or the features of the team. It must give no right on the Info (spec 001011) or on the board (spec 003587).

Reason: The owner decided on 2026-12-16 that the permission `team.manage` goes away and that each setting of a team is only in the Verwaltung. The name, the features and the list of the teams belong to the organisation, so they stay with the admins. A team still decides who holds its own roles, and the role "Leitung" holds `team.role.manage` (spec 003545).

Test: A unit test finds no key `team.manage` in the catalogue. An integration test makes a role and adds a membership as a person with only `team.role.manage` and gets 201 each time. The same person gets 403 for a new name, for a switch of `calendar`, for a new language and for a new CD variant. A person with `org.admin.team.manage` gets 200 for each of these.
