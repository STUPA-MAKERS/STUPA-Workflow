---
id: "003904"
title: The tab Zuordnungen shows one entry for each OIDC group
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-21
structures:
  - "003513"
implementation: null
scope:
  - frontend/src/app/pages/admin/roles
  - frontend/src/app/app.routes.ts
---

# The tab Zuordnungen shows one entry for each OIDC group

The tab "Zuordnungen" (spec 003528) must show one entry for each OIDC group that has an OIDC mapping (spec 003704). Below the group, the entry must list each role that the group gives, with the team of the role. A person must be able to add a role to a group and to remove a role from a group in the entry. A new entry must take the name of an OIDC group and at least one role. An OIDC mapping must have no condition and no other field.

Reason: A person thinks from the group: one group gives several roles in one team or in several teams.

Test: A UI test finds one entry for a group with two mappings and both roles below it, adds a third role to the group and removes one. A UI test makes a new entry with a group and one role.
