---
id: "003711"
title: The migration writes the OIDC mappings so that the sync gives the roles of before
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

# The migration writes the OIDC mappings so that the sync gives the roles of before

The migration must set the two lists of spec 003710 on the OIDC mappings that it makes for a Gremium (spec 003560):

| Old row | `requiredGroups` | `excludedGroups` |
| --- | --- | --- |
| `gremium_role_mapping` to a role R | Each group of a `gremium_membership_mapping` of the Gremium. | Each group with a `gremium_role_mapping` to a role of the Gremium that the old sync put before R: more permissions on the day of the migration, then the lower key. |
| `gremium_membership_mapping` | Empty. | Each group with a `gremium_role_mapping` of the Gremium. |

The migration must make no mapping from a `gremium_role_mapping` of a Gremium without a `gremium_membership_mapping`. It must make no mapping whose group is in its own `excludedGroups`. A mapping from a `group_mapping` must get two empty lists. The first sync of an account after the migration must start no membership of a role of a Gremium that the account did not hold before the migration with the same groups.

Reason: The old sync gave a role of a Gremium only to a person in a member group, and only one role in each Gremium. Mappings without a condition give a role to a person with only the role group. They also give the holder of a mapped role the role `member`, often with the right to vote. No person must get a role from the migration.

Test: A migration test makes a Gremium with the member group `m` and the role groups `g1` (role "vorstand") and `g2` (a role with fewer permissions). It runs the migration and then the sync for four accounts. The account with only `g1` holds no role. The account with `m` holds `member`. The account with `m` and `g2` holds only the role of `g2`. The account with `m`, `g1` and `g2` holds only "vorstand".
