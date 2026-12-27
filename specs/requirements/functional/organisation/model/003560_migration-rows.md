---
id: "003560"
title: The migration makes roles, memberships and OIDC mappings from the old rows
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The migration makes roles, memberships and OIDC mappings from the old rows

The migration must make the new rows from the old rows as follows:

| Old rows | New rows |
| --- | --- |
| A global role | A role of the root team with the source `oidc`, with its permissions. |
| A Gremium role | A role of the team of the Gremium with the source `oidc`, with its permissions. |
| `group_mapping`, `gremium_role_mapping` | An OIDC mapping to the role. |
| `gremium_membership_mapping` | An OIDC mapping to the role with the key `member` of the team. |
| `gremium_membership` | A membership with the source `oidc`. |
| The OIDC groups of an account that a `group_mapping` names | A membership of the mapped role of the root team with the source `oidc`. |
| `role_assignment` | A membership with the source `bootstrap`. |
| `team_member` | A membership with the source `manual` of a role of the team: "Leitung" for `manager`, "Mitglied" for `member` (spec 003545). |
| `delegation_substitute` | A membership with the source `manual` of a role "Stellvertretung" of the team that holds `team.vote.substitute`, `team.view`, `team.meeting.view`, `team.board.view` and `team.board.edit`; the member of the row goes into its list of represented persons (spec 003563). |

The migration must make no membership of the role `member` of the root team (spec 003540) and no membership for a merged account. The start date of a membership must be the day of `created_at` of the old row, or the day of the migration when the old row has none. When a new role gets a key that the team has, the migration must add the lowest free number as a suffix. The migration must make no fixed role: the old roles `vorstand`, `manager` and `member` of a Gremium stay roles with their permissions.

Reason: Each right of each person must be the same before and after the migration. The sources follow from where the old rows came from: the IdP, the bootstrap or a person. A substitute was a member of the team of the Gremium, so the substitute read its page and its meetings and worked on its board.

Test: A migration test makes one row of each old table, runs the migration and finds the rows of the table of this rule. An integration test compares the permissions of each person in each team before and after.
