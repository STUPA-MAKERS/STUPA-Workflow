---
id: "003210"
title: The database models of the module teams
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/teams/models.py
scope:
  - backend/app/modules/teams
---

# The database models of the module teams

The SQLAlchemy models of the module `teams` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Team {
    +name: TEXT NULL
    +parent_id: CHAR NULL
    +gremium_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class TeamInfo {
    +team_id: CHAR PK
    +body_md: TEXT
    +links: JSONB
    +version: INTEGER
    +updated_at: DATETIME
    +updated_by: CHAR NULL
  }
  class TeamMember {
    +team_id: CHAR PK
    +principal_id: CHAR PK
    +role: TEXT in member, manager
  }
  class Gremium
  class Principal
  Team "*" --> "1" Team : parent_id, RESTRICT
  Team "1" --> "1" Gremium : gremium_id, CASCADE
  TeamInfo "*" --> "1" Principal : updated_by, SET NULL
  TeamInfo "1" --> "1" Team : team_id, CASCADE
  TeamMember "*" --> "1" Principal : principal_id, CASCADE
  TeamMember "*" --> "1" Team : team_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Team` | backend/app/modules/teams/models.py | A team: the inherent team of a Gremium or a free team with its own members. |
| `TeamInfo` | backend/app/modules/teams/models.py | The Info tab of a free team: one Markdown text and a list of labelled links. |
| `TeamMember` | backend/app/modules/teams/models.py | A member of a free team, with the role ``member`` or ``manager``. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
