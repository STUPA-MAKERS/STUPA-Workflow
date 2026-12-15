---
id: "003521"
title: One mapping links an OIDC group to a role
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

# One mapping links an OIDC group to a role

The platform must have one kind of OIDC mapping: an OIDC group to a role with the source `oidc`, of any team. A mapping to a role with the source `manual` must get 422. On each login and each check of the account at the IdP, the platform must start a membership with the source `oidc` for each mapped role that the person does not hold, with the start date today. It must end each membership with the source `oidc` whose group the person lost, with the end date yesterday. It must not delete a membership with the source `oidc`.

Reason: Today three kinds of mappings link a group to a global role, a Gremium membership and a Gremium role. One kind is enough, because a membership in a team is a role of the team. The end date keeps the history of the roles from the IdP.

Test: An integration test logs a person in with a group, then without it, and finds one membership with a start and an end date.
