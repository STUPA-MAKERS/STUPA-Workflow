---
id: "003186"
title: The database models of the module application_types
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/application_types/models.py
  - backend/app/modules/forms/models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/teams/models.py
scope:
  - backend/app/modules/application_types
---

# The database models of the module application_types

The SQLAlchemy models of the module `application_types` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class ApplicationType {
    +gremium_id: CHAR NULL
    +key: TEXT
    +name_i18n: JSONB
    +has_budget: BOOLEAN
    +signature_rows: JSONB
    +attachment_required: BOOLEAN
    +comparison_offers: JSONB NULL
    +retention_months: INTEGER NULL
    +group_id: CHAR NULL
    +position: INTEGER
    +public: BOOLEAN
    +active_form_version_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ApplicationTypeGroup {
    +name_i18n: JSONB
    +text_i18n: JSONB
    +position: INTEGER
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ApplicationTypeTeam {
    +type_id: CHAR PK
    +team_id: CHAR PK
  }
  class FormVersion
  class Gremium
  class Team
  ApplicationType "*" --> "1" ApplicationTypeGroup : group_id, SET NULL
  ApplicationType "*" --> "1" FormVersion : active_form_version_id, SET NULL
  ApplicationType "*" --> "1" Gremium : gremium_id, CASCADE
  ApplicationTypeTeam "*" --> "1" ApplicationType : type_id, CASCADE
  ApplicationTypeTeam "*" --> "1" Team : team_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `ApplicationType` | backend/app/modules/application_types/models.py | Application type. |
| `ApplicationTypeGroup` | backend/app/modules/application_types/models.py | A group of Antragsarten in step 1 of the apply wizard (spec 001180). |
| `ApplicationTypeTeam` | backend/app/modules/application_types/models.py | A team of the audience of an Antragsart (spec 003450). |
| `FormVersion` | backend/app/modules/forms/models.py | The model of the table form_version of the module forms. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `Team` | backend/app/modules/teams/models.py | The model of the table team of the module teams. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
