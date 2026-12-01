---
id: "003207"
title: The database models of the module privacy
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/privacy/models.py
scope:
  - backend/app/modules/privacy
---

# The database models of the module privacy

The SQLAlchemy models of the module `privacy` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class ErasureRequest {
    +subject_type: TEXT in applicant, principal
    +application_id: CHAR NULL
    +principal_id: CHAR NULL
    +email: CITEXT NULL
    +status: TEXT in open, executed, rejected
    +requested_by: TEXT NULL
    +handled_by: TEXT NULL
    +handled_at: DATETIME NULL
    +reason: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PrivacySettings {
    +id: INTEGER PK
    +default_retention_months: INTEGER
  }
  class Application
  class Principal
  ErasureRequest "*" --> "1" Application : application_id, SET NULL
  ErasureRequest "*" --> "1" Principal : principal_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `ErasureRequest` | backend/app/modules/privacy/models.py | Erasure request (GDPR Art. |
| `PrivacySettings` | backend/app/modules/privacy/models.py | Platform-wide privacy config (single row id=1). |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
