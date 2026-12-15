---
id: "003570"
title: A team in use by the IdP or by a meeting is not archived
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A team in use by the IdP or by a meeting is not archived

The archive of a team must get 409 while one of these is true:

- A role of the team has an OIDC mapping (`team_has_oidc_mappings`).
- A condition of spec 003535 is true (`team_feature_in_use`).
- A child team of the team is not archived (`team_has_sub_teams`).

A new OIDC mapping to a role of an archived team must get 409 `team_archived`.

Reason: The OIDC sync would start the memberships again on the next login. A live meeting, an open vote or an Antragsart needs a team that works. A child team below an archived parent has no place in the list.

Test: An integration test archives a team whose role has an OIDC mapping and gets 409. After the delete of the mapping, the archive gets 200. An OIDC mapping to a role of the archived team gets 409.
