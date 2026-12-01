---
id: "003188"
title: The database models of the module audit
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/audit/models.py
scope:
  - backend/app/modules/audit
---

# The database models of the module audit

The SQLAlchemy models of the module `audit` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class AuditEntry {
    +id: BIGINT PK
    +actor: TEXT NULL
    +action: TEXT
    +target_type: TEXT NULL
    +target_id: TEXT NULL
    +at: DATETIME
    +data: JSONB
    +prev_hash: BLOB NULL
    +hash: BLOB
  }
  class AuditVerification {
    +started_at: DATETIME
    +finished_at: DATETIME NULL
    +valid: BOOLEAN
    +checked: BIGINT
    +broken_at: BIGINT NULL
    +reason: TEXT NULL
    +trigger: TEXT in cron, manual, restore
    +triggered_by: TEXT NULL
    +id: CHAR PK
  }
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `AuditEntry` | backend/app/modules/audit/models.py | One link of the append-only, sha256-chained audit log. |
| `AuditVerification` | backend/app/modules/audit/models.py | One stored result of a full chain check. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
