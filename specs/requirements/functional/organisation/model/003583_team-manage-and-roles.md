---
id: "003583"
title: team.manage changes a team and team.roles changes its roles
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

# team.manage changes a team and team.roles changes its roles

The right to manage a team must be two permissions of the scope `team`:

| Permission | The holder can, in the team |
| --- | --- |
| `team.manage` | Change the name and the other settings of the team, switch its features `board`, `info` and `calendar` (spec 003569) and make child teams (spec 003565). |
| `team.roles` | Make, change and delete the roles of the team (spec 003546), and add, change and remove the memberships of its roles with the source `manual` (spec 003506). |

`team.manage` must give no right on a role or a membership. `team.roles` must give no right on the settings, the features or the child teams. Neither must give a right on the Info (spec 001011) or on the board (spec 003587).

Reason: The person who decides who is in a team is not always the person who sets up its pages. With two permissions, a team gives each job to its own role. A role "Leitung" holds both (spec 003545).

Test: An integration test renames a team with only `team.manage` and gets 200, and makes a role of it and gets 403. A person with only `team.roles` makes a role and adds a membership and gets 201 each time, and gets 403 for a new name and for a switch of `calendar`.
