---
id: "003565"
title: Only admin.teams makes a team and changes its name
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
replaces:
  - "003065"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Only admin.teams makes a team and changes its name

Only a person with `admin.teams` must be able to make a team, with or without a parent, and to change the name or the slug of a team. Each other person must get 403 for these requests. The permission `team.create` must not exist. `team.manage` must give no right to make a child team and no right to change the name or the slug (spec 003583).

Reason: The owner decided on 2026-12-16 that a team is made, renamed, archived and deleted only in the Verwaltung (spec 003598, 003599). The page Teams of the Verwaltung opens only with `admin.teams` (spec 003597), so one permission holds these rights.

Test: An integration test makes a team and a child team with `admin.teams` and gets 201 each time, and changes the name of a team and gets 200. A person with `team.manage` in a team gets 403 for a child team of this team and for a new name. A person without `admin.teams` gets 403 for a new team. A unit test finds no key `team.create` in the catalogue.
