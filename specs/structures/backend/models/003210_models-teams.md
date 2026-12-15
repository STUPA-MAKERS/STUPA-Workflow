---
id: "003210"
title: The database models of the module teams
kind: structure
status: draft
owner: frederikbeimgraben
updated: 2026-12-15
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/site_config/models.py
  - backend/app/modules/teams/models.py
scope:
  - backend/app/modules/teams
---

# The database models of the module teams

The SQLAlchemy models of the module `teams` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Membership {
    +principal_id: CHAR
    +role_id: CHAR
    +valid_from: DATE
    +valid_until: DATE NULL
    +source: TEXT in oidc, manual, bootstrap
    +granted_by: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class MembershipRepresents {
    +membership_id: CHAR PK
    +principal_id: CHAR PK
  }
  class OidcMapping {
    +oidc_group: TEXT
    +role_id: CHAR
    +id: CHAR PK
  }
  class Role {
    +team_id: CHAR
    +key: TEXT
    +name_i18n: JSONB
    +source: TEXT in oidc, manual
    +holder_limit: INTEGER NULL
    +term_end_day: INTEGER NULL
    +term_end_month: INTEGER NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class RolePermission {
    +role_id: CHAR PK
    +permission: TEXT PK
  }
  class Team {
    +name: TEXT NULL
    +slug: TEXT NULL
    +is_root: BOOLEAN
    +features: ARRAY
    +chair_role_id: CHAR NULL
    +default_lang: TEXT
    +cd_variant_id: CHAR NULL
    +archived_at: DATETIME NULL
    +parent_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class TeamIdAlias {
    +old_id: CHAR PK
    +team_id: CHAR
  }
  class TeamInfo {
    +team_id: CHAR PK
    +body_md: TEXT
    +links: JSONB
    +version: INTEGER
    +updated_at: DATETIME
    +updated_by: CHAR NULL
  }
  class TeamMeetingSettings {
    +team_id: CHAR PK
    +allow_vote_delegation: BOOLEAN
    +delegation_lead_minutes: INTEGER
    +delegation_allow_external: BOOLEAN
    +delegation_max_per_delegate: INTEGER
    +delegation_in_elections: BOOLEAN
    +quorum_percent: INTEGER NULL
    +quorum_min_present: INTEGER NULL
    +repeat_quorum_percent: INTEGER NULL
    +term_start_month: INTEGER
    +guests_may_vote: BOOLEAN
    +protocols_public: BOOLEAN
    +protocol_recipients: ARRAY
  }
  class TeamMember {
    +team_id: CHAR PK
    +principal_id: CHAR PK
    +role: TEXT in member, manager
  }
  class CdVariant
  class Principal
  Membership "*" --> "1" Principal : principal_id, CASCADE
  Membership "*" --> "1" Role : role_id, RESTRICT
  MembershipRepresents "*" --> "1" Membership : membership_id, CASCADE
  MembershipRepresents "*" --> "1" Principal : principal_id, CASCADE
  OidcMapping "*" --> "1" Role : role_id, CASCADE
  Role "*" --> "1" Team : team_id, CASCADE
  RolePermission "*" --> "1" Role : role_id, CASCADE
  Team "*" --> "1" CdVariant : cd_variant_id, SET NULL
  Team "*" --> "1" Role : chair_role_id, SET NULL
  Team "*" --> "1" Team : parent_id, RESTRICT
  TeamIdAlias "*" --> "1" Team : team_id, CASCADE
  TeamInfo "*" --> "1" Principal : updated_by, SET NULL
  TeamInfo "1" --> "1" Team : team_id, CASCADE
  TeamMeetingSettings "1" --> "1" Team : team_id, CASCADE
  TeamMember "*" --> "1" Principal : principal_id, CASCADE
  TeamMember "*" --> "1" Team : team_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Membership` | backend/app/modules/teams/models.py | A person holds a role in a term, from a source (spec 003518). |
| `MembershipRepresents` | backend/app/modules/teams/models.py | A voting member whom a substitute represents (spec 003563). |
| `OidcMapping` | backend/app/modules/teams/models.py | An OIDC group gives a role with the source ``oidc`` (spec 003521). |
| `Role` | backend/app/modules/teams/models.py | A role of one team (spec 003517). |
| `RolePermission` | backend/app/modules/teams/models.py | One permission of the catalogue held by a role (spec 003537). |
| `Team` | backend/app/modules/teams/models.py | A group of persons: the root team or any other team (spec 003514). |
| `TeamIdAlias` | backend/app/modules/teams/models.py | The old id of the own team of a Gremium and the team it went into (spec 003525). |
| `TeamInfo` | backend/app/modules/teams/models.py | The Info tab of a free team: one Markdown text and a list of labelled links. |
| `TeamMeetingSettings` | backend/app/modules/teams/models.py | The settings of the feature ``meetings`` of a team: the former columns of ``gremium``. |
| `TeamMember` | backend/app/modules/teams/models.py | A member of a free team, with the role ``member`` or ``manager``. |
| `CdVariant` | backend/app/modules/site_config/models.py | The model of the table cd_variant of the module site_config. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
