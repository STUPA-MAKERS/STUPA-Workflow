---
id: "003579"
title: org.admin.office.assign reads and revokes each delegation
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/delegations
  - frontend/src/app/pages/admin
  - frontend/src/app/features/meetings
---

# org.admin.office.assign reads and revokes each delegation

The permission `admin.delegations` must not exist. A person with `org.admin.office.assign` must be able to read each delegation of each meeting and to revoke it. The platform must have no admin page of the delegations and no admin page of a substitute pool. The page of a meeting must show its delegations to this person with the action to revoke one. An audit entry of a delegation must link to its meeting.

Reason: The substitutes of a team are holders of a role (spec 003524), and a person with `org.admin.office.assign` gives this role (spec 003506). The old page showed the pool and the delegations of all Gremien. The pool is now on the pages of the roles, and a delegation belongs to one meeting.

Test: An integration test reads and revokes a delegation of a meeting of a different team with `org.admin.office.assign` and gets 403 without it. A frontend unit test finds no entry "Vertretung / Delegation" in the admin navigation. A unit test finds no key `admin.delegations` in the catalogue.
