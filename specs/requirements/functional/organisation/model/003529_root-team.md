---
id: "003529"
title: Exactly one team is the root team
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

# Exactly one team is the root team

Exactly one team must be the root team. The root team stands for the organisation. No request must be able to set or clear the flag of the root team. The root team must not get a parent (422). A delete or an archive of the root team must get 409 `team_is_root`. The migration must give the root team the name of the site from the branding. A person with `org.admin.team.manage` can change its name.

Reason: The roles of the organisation need a team, like each role (spec 003517). A fixed root team gives them one place that cannot go away.

Test: An integration test reads exactly one root team after the migration. A parent for it gets 422. A delete and an archive of it get 409.
