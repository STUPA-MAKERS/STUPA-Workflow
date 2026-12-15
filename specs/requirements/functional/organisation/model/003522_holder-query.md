---
id: "003522"
title: One query answers who holds a role or a permission on a date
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

# One query answers who holds a role or a permission on a date

One function of the module `teams` must answer the persons who hold a role, or a permission in a team, on a date. It must count the valid memberships of each source and leave out an account that is not active or that is merged. The permission check of a request, the flow guards, the recipients of mails and flow actions, the candidates of a transition, the members and the quorum of a team, the substitutes, the signatures of documents and protocols, and the MCP must use this function and no other read of memberships.

Reason: One read gives one answer. Today the recipient `role` reads only the bootstrap rows and misses the roles from the IdP.

Test: A review finds no read of the membership table outside this function. An integration test finds a person with a role from the IdP in the addresses of a mail with the recipient `role`.
