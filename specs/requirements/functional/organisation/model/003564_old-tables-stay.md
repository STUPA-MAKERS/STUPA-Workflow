---
id: "003564"
title: The old tables go in a later release than the migration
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

# The old tables go in a later release than the migration

The migration that fills the new tables must not delete the old tables of roles, members and mappings. The migration that deletes the old tables must be in a later release than the release in which the last code read of them goes (spec 003522).

Reason: The old tables let a release go back while the new model proves itself.

Test: A migration test finds the old tables after the migration to the new model. A review of the migration that deletes them finds no read of them in the code of the release before.
