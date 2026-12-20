---
id: "003564"
title: The team migration deletes the eleven old tables
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
structures:
  - "003513"
implementation: null
scope:
  - backend/migrations
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The team migration deletes the eleven old tables

The migration to the new model (spec 003525) must delete these eleven tables, after it made the new rows from their rows (spec 003560):

- `gremium_role`, `gremium_membership`, `gremium_membership_mapping`, `gremium_role_mapping`, `delegation_substitute` and `gremium_info`;
- `role`, `role_permission`, `role_assignment`, `group_mapping` and `team_member`.

After the migration, the code must hold no model of these tables and no read of them. The downgrade must make each of the eleven tables again, with its columns and its constraints. Each table must have no row, except `role` and `role_permission`: they must hold the role with the key `admin`, with the id of the role `admin` of the root team and with each permission key of the catalogue before the migration.

Reason: A frozen table is a second model that each reader must learn, and it keeps the old names in the code. A downgrade with empty tables gives the old schema back, so that an older release starts. An older release makes no role: its bootstrap only looks for the role with the key `admin`. With this role, the bootstrap makes an admin, and the admin then sets the roles again.

Test: A migration test makes one row in each of the eleven tables, runs the migration and finds none of the tables. It runs the downgrade and finds each of the eleven tables: nine with no row, and in `role` only the role with the key `admin`, with its permissions in `role_permission`. A unit test reads the tables of the metadata and finds none of the eleven names.
