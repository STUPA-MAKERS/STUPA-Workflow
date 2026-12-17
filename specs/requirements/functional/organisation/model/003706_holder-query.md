---
id: "003706"
title: One query answers who holds a role or a permission on a date
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "003508"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# One query answers who holds a role or a permission on a date

One holder query of the module `teams` must answer the persons who hold a role, or a permission in a team, on a date. It must count the valid memberships of each source and the role `member` of the root team (spec 003540). These places must use the holder query for each decision of a right, a recipient or a holder:

- The permission check of a request and of an OAuth token.
- The flow guards `roleIs` and `applicantRoleIs`, and the candidates of a transition.
- The recipients `role` and `permission` of a mail rule and of a flow action.
- The members, the voting members and the quorum of a team, and the substitutes.
- The signatures of documents and protocols.
- The reads of the MCP.

Only the module `teams` must read the tables of the memberships. After the switch to the new model, no code must read the old tables of roles, members and mappings (spec 003564).

Reason: One read gives one answer. The recipient `role` read only the bootstrap rows and missed the roles from the IdP.

Test: An import-linter contract and a review find no read of the membership tables outside the module `teams`. An integration test finds a person with a role from the IdP in the addresses of a mail with the recipient `role`, and a `roleIs` guard is true for a holder of a role with the source `manual`.
