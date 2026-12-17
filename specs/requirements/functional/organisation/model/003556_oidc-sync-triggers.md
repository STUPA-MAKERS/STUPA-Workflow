---
id: "003556"
title: The OIDC sync runs at each event that can change a role from the IdP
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

# The OIDC sync runs at each event that can change a role from the IdP

The OIDC sync (spec 003555) of an account must run at each OIDC login of the account and at each check of the account at the IdP. It must run for each account with the group after a make, a change or a delete of an OIDC mapping. It must run for the account that stays after a merge of accounts (spec 003511). It must run after a holder of `org.admin.user.revoke_groups` cleared the groups of an account (spec 000158).

Reason: A deleted OIDC mapping must take its rights at once, not at the next login of each person.

Test: An integration test deletes an OIDC mapping and finds the membership of a person who did not log in again ended. An integration test clears the groups of an account and finds each membership with the source `oidc` ended.
