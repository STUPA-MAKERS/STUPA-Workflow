---
id: "003198"
title: The database models of the module forms
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/application_types/models.py
  - backend/app/modules/forms/models.py
scope:
  - backend/app/modules/forms
---

# The database models of the module forms

The SQLAlchemy models of the module `forms` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class FormField {
    +form_version_id: CHAR
    +key: TEXT
    +type: TEXT
    +label_i18n: JSONB
    +help_i18n: JSONB NULL
    +required: BOOLEAN
    +validation: JSONB
    +visible_if: JSONB NULL
    +compute: JSONB NULL
    +options: JSONB NULL
    +order: INTEGER
    +is_pii: BOOLEAN
    +is_promoted: BOOLEAN
    +promote_target: TEXT NULL
    +display_format: TEXT NULL
    +id: CHAR PK
  }
  class FormVersion {
    +application_type_id: CHAR
    +version: INTEGER
    +active: BOOLEAN
    +created_by: CHAR NULL
    +description_i18n: JSONB NULL
    +rules: JSONB
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ApplicationType
  FormField "*" --> "1" FormVersion : form_version_id, CASCADE
  FormVersion "*" --> "1" ApplicationType : application_type_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `FormField` | backend/app/modules/forms/models.py | One field definition of a form version. |
| `FormVersion` | backend/app/modules/forms/models.py | One form version of an application type. |
| `ApplicationType` | backend/app/modules/application_types/models.py | The model of the table application_type of the module application_types. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
