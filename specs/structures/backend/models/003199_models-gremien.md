---
id: "003199"
title: The database models of the module gremien
kind: structure
status: draft
owner: frederikbeimgraben
updated: 2026-12-15
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/site_config/models.py
  - backend/app/modules/teams/models.py
scope:
  - backend/app/modules/gremien
---

# The database models of the module gremien

The SQLAlchemy models of the module `gremien` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class DelegationSubstitute {
    +gremium_id: CHAR
    +member_principal_id: CHAR NULL
    +substitute_principal_id: CHAR
    +created_by: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class GremiumInfo {
    +gremium_id: CHAR PK
    +body_md: TEXT
    +links: JSONB
    +version: INTEGER
    +updated_at: DATETIME
    +updated_by: CHAR NULL
  }
  class GremiumMembership {
    +principal_id: CHAR
    +gremium_id: CHAR
    +gremium_role_id: CHAR
    +id: CHAR PK
  }
  class GremiumMembershipMapping {
    +gremium_id: CHAR
    +oidc_group: TEXT
    +id: CHAR PK
  }
  class GremiumOld {
    +name: TEXT
    +slug: TEXT
    +cd_variant_id: CHAR NULL
    +default_lang: TEXT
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
    +chair_role_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class GremiumRole {
    +gremium_id: CHAR
    +key: TEXT
    +name_i18n: JSONB
    +permissions: JSONB
    +id: CHAR PK
  }
  class GremiumRoleMapping {
    +gremium_role_id: CHAR
    +oidc_group: TEXT
    +id: CHAR PK
  }
  class CdVariant
  class Principal
  class Role
  DelegationSubstitute "*" --> "1" GremiumOld : gremium_id, CASCADE
  DelegationSubstitute "*" --> "1" Principal : member_principal_id, CASCADE
  DelegationSubstitute "*" --> "1" Principal : substitute_principal_id, CASCADE
  GremiumInfo "*" --> "1" Principal : updated_by, SET NULL
  GremiumInfo "1" --> "1" GremiumOld : gremium_id, CASCADE
  GremiumMembership "*" --> "1" GremiumOld : gremium_id, CASCADE
  GremiumMembership "*" --> "1" GremiumRole : gremium_role_id, RESTRICT
  GremiumMembership "*" --> "1" Principal : principal_id, CASCADE
  GremiumMembershipMapping "*" --> "1" GremiumOld : gremium_id, CASCADE
  GremiumOld "*" --> "1" CdVariant : cd_variant_id, RESTRICT
  GremiumOld "*" --> "1" Role : chair_role_id, SET NULL
  GremiumRole "*" --> "1" GremiumOld : gremium_id, CASCADE
  GremiumRoleMapping "*" --> "1" GremiumRole : gremium_role_id, RESTRICT
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `DelegationSubstitute` | backend/app/modules/gremien/models.py | Pool entry that lets a substitute represent a member. |
| `GremiumInfo` | backend/app/modules/gremien/models.py | The Info tab of a Gremium: one Markdown text and a list of labelled links. |
| `GremiumMembership` | backend/app/modules/gremien/models.py | Membership of a principal in a gremium, derived from the OIDC groups. |
| `GremiumMembershipMapping` | backend/app/modules/gremien/models.py | Map an OIDC group to the membership in one gremium. |
| `GremiumOld` | backend/app/modules/gremien/models.py | The frozen table ``gremium`` of the old model, kept for the downgrade (spec 003564). |
| `GremiumRole` | backend/app/modules/gremien/models.py | Gremium-specific role. |
| `GremiumRoleMapping` | backend/app/modules/gremien/models.py | Map an OIDC group to a role in a gremium. |
| `CdVariant` | backend/app/modules/site_config/models.py | The model of the table cd_variant of the module site_config. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `Role` | backend/app/modules/teams/models.py | The model of the table team_role of the module teams. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
