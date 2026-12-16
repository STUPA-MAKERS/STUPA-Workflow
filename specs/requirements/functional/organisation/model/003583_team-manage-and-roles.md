---
id: "003583"
title: team.manage switches features of a team and team.roles changes its roles
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# team.manage switches features of a team and team.roles changes its roles

The right to manage a team must be two permissions of the scope `team`:

| Permission | The holder can, in the team |
| --- | --- |
| `team.manage` | Switch the features `board`, `info` and `calendar` of the team (spec 003569) and change its language and its CD variant. |
| `team.roles` | Make, change and delete the roles of the team (spec 003546), and add, change and remove the memberships of its roles with the source `manual` (spec 003506). |

`team.manage` must give no right on a role or a membership. It must give no right to make, archive or delete a team, to make a child team, or to change the name, the slug or the parent of the team: only `admin.teams` gives these rights (spec 003530, 003565, 003566, 003567). `team.roles` must give no right on the settings or the features. Neither must give a right on the Info (spec 001011) or on the board (spec 003587).

Reason: The person who decides who is in a team is not always the person who sets up its pages. With two permissions, a team gives each job to its own role. A role "Leitung" holds both (spec 003545). The name of a team and the list of the teams belong to the organisation, so they stay with the admins.

Test: An integration test switches `calendar` of a team with only `team.manage` and gets 200. The same person gets 403 for a new name, for a child team and for a new role. A person with only `team.roles` makes a role and adds a membership and gets 201 each time, and gets 403 for a new name and for a switch of `calendar`.
