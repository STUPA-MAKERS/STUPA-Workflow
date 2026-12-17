---
id: "003545"
title: A new team gets the roles Leitung and Mitglied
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

# A new team gets the roles Leitung and Mitglied

The platform must make two roles with a new team: "Leitung" (EN "Lead") and "Mitglied" (EN "Member"). Both must have the source `manual`. They must hold these permissions:

| Role | Permissions |
| --- | --- |
| "Mitglied" | `team.view`, `team.board.view`, `team.board.edit` |
| "Leitung" | `team.view`, `team.board.view`, `team.board.edit`, `team.role.manage`, `team.board.configure`, `team.info.edit` |

A new team must have no member: the person who makes the team must get no membership of a role of the team. A person with the right of spec 003506 gives the first membership. The two roles must be roles like each other role: a person with the right of spec 003546 can change, rename and delete them.

Reason: A new team needs a role for the person who leads it and a role for its other members. The two roles are a start and not a part of the code, so each team can change them. Only an admin makes a team (spec 003565), and the admin is not always a member of it. The owner decided on 2026-12-16 that the admin gets no membership.

Test: An integration test makes a team and reads the two roles with the permissions of the table and no membership of a role of the team. It renames and deletes "Mitglied" and gets 200.
