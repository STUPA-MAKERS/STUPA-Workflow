---
id: "003558"
title: The erasure of an account keeps its memberships as history
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/teams
---

# The erasure of an account keeps its memberships as history

The erasure of an account must keep the memberships of the account as history with the anonymized account, like the other references to an erased account. It must end each membership that is valid on the day of the erasure with the rule of the removal (spec 003552). It must remove the account from each list of represented persons (spec 003563).

Reason: The history of a role must stay complete: the number of holders on a date stays true without the name.

Test: An integration test erases an account with a running and an ended membership. The history of the role keeps both without the name, and the running one has the end date yesterday.
