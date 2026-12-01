---
id: "003213"
title: The database models of the module translations
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/translations/models.py
scope:
  - backend/app/modules/translations
---

# The database models of the module translations

The SQLAlchemy models of the module `translations` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class UiLanguage {
    +code: TEXT PK
    +name: TEXT
    +active: BOOLEAN
    +created_at: DATETIME
    +updated_at: DATETIME
    +updated_by: TEXT NULL
  }
  class UiTranslation {
    +locale: TEXT PK
    +key: TEXT PK
    +value: TEXT NULL
    +updated_at: DATETIME
    +updated_by: TEXT NULL
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `UiLanguage` | backend/app/modules/translations/models.py | An extra UI language: a BCP 47 code, its native name and the switch `active`. |
| `UiTranslation` | backend/app/modules/translations/models.py | The override of one UI text in one locale. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
