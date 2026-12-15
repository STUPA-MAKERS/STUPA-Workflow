---
id: "003520"
title: A role acts only through its permissions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003066"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A role acts only through its permissions

The behaviour of a role must come only from its permissions. The platform must have no fixed role and no forced role in a team other than the root team. The code must not read the key or the name of a role, except the keys `admin` and `member` of the root team. Examples:

| Behaviour | Permission |
| --- | --- |
| The person votes in the meetings of the team and counts for the quorum. | `vote.cast` |
| The person is a substitute in the meetings of the team (spec 003524). | `delegation.substitute` |
| The person changes the settings of the team, switches its features `board`, `info` and `calendar` and makes child teams (spec 003583). | `team.manage` |
| The person changes the roles of the team and their memberships within the limits of spec 003546 and 003506. | `team.roles` |
| The person reads the team (spec 003574). | `team.view` |

Reason: Each organisation names its roles in its own way. When the code reads only permissions, it stays independent of one configuration.

Test: A review of the code finds no comparison with the key of a role, except the keys `admin` and `member` of the root team. An integration test renames the key of a role with `vote.cast` and the person still votes.
