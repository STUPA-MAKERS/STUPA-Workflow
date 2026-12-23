---
id: "003916"
title: The last person who manages the roles stays
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/roles
  - backend/app/modules/admin
  - backend/app/modules/privacy
---

# The last person who manages the roles stays

The platform must refuse a request after which no active account holds `org.admin.role.manage` on that day. The answer must be 409 with the code `last_role_admin`. This applies to each request that takes the permission from a person: a removal or a change of a membership, a change or a delete of a role, a removal of an OIDC mapping, a deactivation, an erasure and a revoke of the rights of an account. The OIDC sync at a login and the end of a term must stay without this check.

Reason: Without a person who manages the roles, nobody can give the permission back in the platform. Only a change of the server configuration then helps. A sync and an end of a term are no requests of a person, so there is nobody to refuse.

Test: An integration test with one account that holds `org.admin.role.manage` tries to end its membership, to deactivate the account and to take the permission from the role. Each request gets 409, and the account keeps the permission. With a second such account, the first request succeeds.
