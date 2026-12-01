---
id: "003193"
title: The database models of the module config_revision
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/config_revision/models.py
scope:
  - backend/app/modules/config_revision
---

# The database models of the module config_revision

The SQLAlchemy models of the module `config_revision` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class ConfigRevision {
    +id: CHAR PK
    +entity_type: TEXT
    +entity_id: TEXT
    +version: INTEGER
    +snapshot: JSONB
    +prev_revision_id: CHAR NULL
    +created_by: TEXT NULL
    +at: DATETIME
  }
  ConfigRevision "*" --> "1" ConfigRevision : prev_revision_id, RESTRICT
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `ConfigRevision` | backend/app/modules/config_revision/models.py | One immutable snapshot of a config entity, linked to its predecessor. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
