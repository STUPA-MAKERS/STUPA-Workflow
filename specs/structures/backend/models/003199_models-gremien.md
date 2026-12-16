---
id: "003199"
title: The database models of the module gremien
kind: structure
status: removed
owner: frederikbeimgraben
updated: 2026-12-15
diagram: class
scope:
  - backend/app/modules/teams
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
  class Principal
  class TeamMeetingSettings
  DelegationSubstitute "*" --> "1" Principal : member_principal_id, CASCADE
  DelegationSubstitute "*" --> "1" Principal : substitute_principal_id, CASCADE
  DelegationSubstitute "*" --> "1" TeamMeetingSettings : gremium_id, CASCADE
  GremiumInfo "*" --> "1" Principal : updated_by, SET NULL
  GremiumInfo "1" --> "1" TeamMeetingSettings : gremium_id, CASCADE
  GremiumMembership "*" --> "1" GremiumRole : gremium_role_id, RESTRICT
  GremiumMembership "*" --> "1" Principal : principal_id, CASCADE
  GremiumMembership "*" --> "1" TeamMeetingSettings : gremium_id, CASCADE
  GremiumMembershipMapping "*" --> "1" TeamMeetingSettings : gremium_id, CASCADE
  GremiumRole "*" --> "1" TeamMeetingSettings : gremium_id, CASCADE
  GremiumRoleMapping "*" --> "1" GremiumRole : gremium_role_id, RESTRICT
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `DelegationSubstitute` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | Pool entry that lets a substitute represent a member. |
| `GremiumInfo` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | The Info tab of a Gremium: one Markdown text and a list of labelled links. |
| `GremiumMembership` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | Membership of a principal in a gremium, derived from the OIDC groups. |
| `GremiumMembershipMapping` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | Map an OIDC group to the membership in one gremium. |
| `GremiumRole` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | Gremium-specific role. |
| `GremiumRoleMapping` | backend/migrations/versions/89ccf09d67b8_drop_old_role_tables.py | Map an OIDC group to a role in a gremium. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `TeamMeetingSettings` | backend/app/modules/teams/models.py | The model of the table team_meeting_settings of the module teams. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
