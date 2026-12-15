---
id: "003555"
title: The OIDC sync starts and ends the memberships with the source oidc
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000160"
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The OIDC sync starts and ends the memberships with the source oidc

The OIDC sync of an account must compare the OIDC groups of the account with the OIDC mappings. It must start a membership with the source `oidc`, with the start date today, for each role that a group of the person maps to and that the person does not hold today through such a membership. It must end each membership with the source `oidc` that is valid today when no group of the person maps to its role. The end date must be yesterday. When such a membership started today, the sync must delete it. The sync must not delete a membership that started before today. The sync must not change a membership with the source `manual` or `bootstrap`.

Reason: The end date keeps the history of the roles from the IdP. A membership that started and ended on one day never gave a right on a full day, and an end before its start is not valid.

Test: An integration test logs a person in with a group, on a later day without it, and finds one membership with a start and an end date. A person with two groups that map to one role keeps the membership when one group goes. A group that comes and goes on one day leaves no membership.
