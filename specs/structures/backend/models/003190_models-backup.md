---
id: "003190"
title: The database models of the module backup
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/backup/models.py
scope:
  - backend/app/modules/backup
---

# The database models of the module backup

The SQLAlchemy models of the module `backup` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Backup {
    +kind: TEXT in manual, scheduled, pre_restore, imported
    +status: TEXT in pending, running, done, failed
    +created_by: TEXT NULL
    +storage_key: TEXT NULL
    +size_bytes: BIGINT NULL
    +checksum: TEXT NULL
    +object_count: INTEGER NULL
    +note: TEXT NULL
    +app_version: TEXT NULL
    +schema_revision: TEXT NULL
    +pinned: BOOLEAN
    +error: TEXT NULL
    +finished_at: DATETIME NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Backup` | backend/app/modules/backup/models.py | One backup archive plus its job state. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
