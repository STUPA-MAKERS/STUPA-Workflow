---
id: "003513"
title: The planned model of teams, roles and memberships
kind: structure
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
diagram: class
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The planned model of teams, roles and memberships

The SQLAlchemy models of teams, roles, permissions, memberships and OIDC mappings must agree with this diagram after the migration (spec 003525). The classes `Role`, `RolePermission`, `Membership`, `MembershipRepresents` and `OidcMapping` replace the tables `role`, `role_permission`, `role_assignment`, `group_mapping`, `gremium_role`, `gremium_membership`, `gremium_membership_mapping`, `gremium_role_mapping`, `delegation_substitute` and `team_member`. The table `gremium` becomes `team_meeting_settings`: each column of the meetings, the delegations, the quorum and the protocols goes into it, and the columns `name`, `default_lang`, `cd_variant_id` and `chair_role_id` go into `team`. The column `slug` of `gremium` and of the old `team` goes away, and the model `Team` must have no column `slug` (spec 003514). The table `gremium_info` goes into `team_info`. Each foreign key to `gremium.id` or to the own team of a Gremium must point to `team.id`. Each column with the name `gremium_id` must get the name `team_id`, and a column with a prefix keeps the prefix: `view_team_id`, `decision_team_id`, `vote_team_id`, `basis_team_id`. The migration must delete the old tables (spec 003564). The downgrade must give each column its old name.

The models must hold these constraints:

- `Role` is unique on `(team_id, key)`, and `OidcMapping` is unique on `(oidc_group, role_id)`.
- Exactly one row of `Team` has `is_root`, and this row has no `parent_id`.
- `Team.chair_role_id` names a role of the same team.
- `Membership.valid_until` is not before `Membership.valid_from`.
- `Membership.granted_by` holds the id of the account that wrote the membership, or `system` for the sync, the bootstrap and the migration.
- `Membership.principal_id` is RESTRICT, because the erasure of an account keeps the row of the account (spec 003558).

## Diagram

```mermaid
classDiagram
  class Team {
    +id: UUID PK
    +name: TEXT
    +parent_id: UUID NULL
    +is_root: BOOL
    +features: TEXT[]
    +chair_role_id: UUID NULL
    +default_lang: TEXT
    +cd_variant_id: UUID NULL
    +archived_at: DATETIME NULL
  }
  class TeamAlias {
    +old_id: UUID PK
    +team_id: UUID
  }
  class TeamInfo {
    +team_id: UUID PK
    +body_md: TEXT
    +links: JSONB
    +version: INT
    +updated_at: DATETIME
    +updated_by: UUID NULL
  }
  class TeamMeetingSettings {
    +team_id: UUID PK
    +allow_vote_delegation: BOOL
    +delegation_lead_minutes: INT
    +delegation_allow_external: BOOL
    +delegation_max_per_delegate: INT
    +delegation_in_elections: BOOL
    +quorum_percent: INT NULL
    +quorum_min_present: INT NULL
    +repeat_quorum_percent: INT NULL
    +term_start_month: INT
    +guests_may_vote: BOOL
    +protocols_public: BOOL
    +protocol_recipients: TEXT[]
  }
  class Role {
    +id: UUID PK
    +team_id: UUID
    +key: TEXT
    +name_i18n: JSONB
    +source: oidc|manual
    +holder_limit: INT NULL
    +term_end_day: INT NULL
    +term_end_month: INT NULL
  }
  class RolePermission {
    +role_id: UUID PK
    +permission: TEXT PK
  }
  class Membership {
    +id: UUID PK
    +principal_id: UUID
    +role_id: UUID
    +valid_from: DATE
    +valid_until: DATE NULL
    +source: oidc|manual|bootstrap
    +granted_by: TEXT NULL
  }
  class MembershipRepresents {
    +membership_id: UUID PK
    +principal_id: UUID PK
  }
  class OidcMapping {
    +id: UUID PK
    +oidc_group: TEXT
    +role_id: UUID
    +required_groups: TEXT[]
    +excluded_groups: TEXT[]
  }
  class Principal
  class CdVariant
  Team "0..1" <-- "*" Team : parent_id, RESTRICT
  Team "1" <-- "*" TeamAlias : team_id, CASCADE
  Team "1" <-- "0..1" TeamInfo : team_id, CASCADE
  Team "1" <-- "0..1" TeamMeetingSettings : team_id, CASCADE
  Team "1" <-- "*" Role : team_id, CASCADE
  Team "*" --> "0..1" Role : chair_role_id, RESTRICT
  Role "1" <-- "*" RolePermission : role_id, CASCADE
  Role "1" <-- "*" Membership : role_id, RESTRICT
  Role "1" <-- "*" OidcMapping : role_id, CASCADE
  Principal "1" <-- "*" Membership : principal_id, RESTRICT
  Principal "0..1" <-- "*" TeamInfo : updated_by, SET NULL
  Membership "1" <-- "*" MembershipRepresents : membership_id, CASCADE
  Principal "1" <-- "*" MembershipRepresents : principal_id, CASCADE
  Team "*" --> "0..1" CdVariant : cd_variant_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Team` | backend/app/modules/teams/models.py | A group of persons; one root team stands for the organisation (spec 003514, 003529). |
| `TeamAlias` | backend/app/modules/teams/models.py | The old id of the own team of a Gremium and the team that now has its data (spec 003525). |
| `TeamInfo` | backend/app/modules/teams/models.py | The text and the links of the feature `info` of a team. |
| `TeamMeetingSettings` | backend/app/modules/teams/models.py | The settings of the feature `meetings` of a team, the former columns of `gremium`. |
| `Role` | backend/app/modules/teams/models.py | A role of one team with a source, a holder limit and a default end of the term (spec 003517). |
| `RolePermission` | backend/app/modules/teams/models.py | One permission of the one catalogue held by a role (spec 003537). |
| `Membership` | backend/app/modules/teams/models.py | A person holds a role in a term, from a source (spec 003518). |
| `MembershipRepresents` | backend/app/modules/teams/models.py | A voting member of the team whom a substitute represents (spec 003563). |
| `OidcMapping` | backend/app/modules/teams/models.py | An OIDC group gives a role with the source `oidc`, with its required and its excluded groups (spec 003704, 003710). |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `CdVariant` | backend/app/modules/site_config/models.py | The corporate-design variant of the documents of a team. |

Reason: Five tables replace ten. A Gremium, a team and the organisation are one concept, and an office, a Vorsitz and a substitute are roles.

Test: `scripts/build_uml.py --check` compares the diagram with the models after the migration. Until then, the review of the migration pull request compares them.
