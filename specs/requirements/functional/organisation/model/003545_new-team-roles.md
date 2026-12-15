---
id: "003545"
title: A new team gets the roles Leitung and Mitglied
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

# A new team gets the roles Leitung and Mitglied

The platform must make two roles with a new team: "Leitung" (EN "Lead") and "Mitglied" (EN "Member"). Both must have the source `manual`. They must hold these permissions:

| Role | Permissions |
| --- | --- |
| "Mitglied" | `team.view`, `todo.read`, `todo.write` |
| "Leitung" | `team.view`, `todo.read`, `todo.write`, `team.manage`, `team.roles`, `todo.configure`, `info.write` |

The person who makes the team must get a membership of "Leitung" that starts on that day. After that, the two roles must be roles like each other role: a person with the right of spec 003546 can change, rename and delete them.

Reason: A new team needs one person who can manage it and a role for its other members. The two roles are a start and not a part of the code, so each team can change them.

Test: An integration test makes a team and reads the two roles with the permissions of the table and one membership of "Leitung" for the maker. It renames and deletes "Mitglied" and gets 200.
