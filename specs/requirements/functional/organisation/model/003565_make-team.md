---
id: "003565"
title: Only org.admin.team.manage makes a team and changes its name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "003065"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Only org.admin.team.manage makes a team and changes its name

Only a person with `org.admin.team.manage` must be able to make a team, with or without a parent, and to change the name of a team. Each other person must get 403 for these requests. The permissions `team.create` and `team.manage` must not exist (spec 003583).

Reason: The owner decided on 2026-12-16 that a team is made, renamed, archived and deleted only in the Verwaltung (spec 003598, 003599). The page Teams of the Verwaltung opens only with `org.admin.team.manage` (spec 003597), so one permission holds these rights.

Test: An integration test makes a team and a child team with `org.admin.team.manage` and gets 201 each time, and changes the name of a team and gets 200. A person with `team.role.manage` in a team gets 403 for a child team of this team and for a new name. A person without `org.admin.team.manage` gets 403 for a new team. A unit test finds no key `team.create` and no key `team.manage` in the catalogue.
