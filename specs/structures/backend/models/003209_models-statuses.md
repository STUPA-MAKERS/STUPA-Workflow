---
id: "003209"
title: The database models of the module statuses
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/statuses/models.py
scope:
  - backend/app/modules/statuses
---

# The database models of the module statuses

The SQLAlchemy models of the module `statuses` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class StatusDef {
    +list_kind: TEXT in order, event
    +key: TEXT
    +position: INTEGER
    +name: JSONB
    +tone: TEXT in neutral, accent, warn, error, muted
    +phase: TEXT in open, done, void
    +is_start: BOOLEAN
    +sets_date: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `StatusDef` | backend/app/modules/statuses/models.py | One status of the status list of an element kind. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
