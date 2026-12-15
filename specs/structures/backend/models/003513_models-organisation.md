---
id: "003513"
title: The planned model of teams, roles and memberships
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
diagram: class
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The planned model of teams, roles and memberships

The SQLAlchemy models of teams, roles, permissions, memberships and OIDC mappings must agree with this diagram after the migration (spec 003525). They replace the tables `role`, `role_permission`, `role_assignment`, `group_mapping`, `gremium_role`, `gremium_membership`, `gremium_membership_mapping`, `gremium_role_mapping`, `delegation_substitute` and `team_member`. The table `gremium` becomes `team_meeting_settings`. The table `gremium_info` goes into `team_info`. Each foreign key to `gremium.id` or to the own team of a Gremium must point to `team.id`.

## Diagram

```mermaid
classDiagram
  class Team {
    +id: UUID PK
    +name: TEXT
    +slug: TEXT UNIQUE
    +parent_id: UUID NULL
    +is_root: BOOL
    +features: TEXT[]
    +chair_role_id: UUID NULL
  }
  class TeamMeetingSettings {
    +team_id: UUID PK
    +quorum_percent: INT NULL
    +delegation_lead_minutes: INT
    +term_start_month: INT
    +protocols_public: BOOL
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
    +represents_principal_id: UUID NULL
    +granted_by: TEXT NULL
  }
  class OidcMapping {
    +id: UUID PK
    +oidc_group: TEXT
    +role_id: UUID
  }
  class Principal
  Team "0..1" <-- "*" Team : parent_id, RESTRICT
  Team "1" <-- "0..1" TeamMeetingSettings : team_id, CASCADE
  Team "1" <-- "*" Role : team_id, CASCADE
  Team "*" --> "0..1" Role : chair_role_id, SET NULL
  Role "1" <-- "*" RolePermission : role_id, CASCADE
  Role "1" <-- "*" Membership : role_id, RESTRICT
  Role "1" <-- "*" OidcMapping : role_id, CASCADE
  Principal "1" <-- "*" Membership : principal_id, CASCADE
  Principal "0..1" <-- "*" Membership : represents_principal_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Team` | backend/app/modules/teams/models.py | A group of persons; one root team stands for the organisation (spec 003514). |
| `TeamMeetingSettings` | backend/app/modules/teams/models.py | The settings of the feature `meetings` of a team, the former columns of `gremium`. |
| `Role` | backend/app/modules/teams/models.py | A role of one team with a source, a holder limit and a default end of the term (spec 003517). |
| `RolePermission` | backend/app/modules/teams/models.py | One permission of the one catalogue held by a role. |
| `Membership` | backend/app/modules/teams/models.py | A person holds a role in a term, from a source (spec 003518). |
| `OidcMapping` | backend/app/modules/teams/models.py | An OIDC group gives a role with the source `oidc` (spec 003521). |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: Four tables replace eleven. A Gremium, a team and the organisation are one concept, and an office, a Vorsitz and a substitute are roles.

Test: `scripts/build_uml.py --check` compares the diagram with the models after the migration. Until then, the review of the migration pull request compares them.
